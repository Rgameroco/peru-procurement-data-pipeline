"""Infraestructura del lakehouse: S3 (bronze/silver/gold), Glue (catálogo, job, crawler) y Athena."""
from pathlib import Path

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_athena as athena
from aws_cdk import aws_glue as glue
from aws_cdk import aws_iam as iam
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_assets as assets
from constructs import Construct

ROOT = Path(__file__).resolve().parent.parent
SILVER_TABLES = ["tenders", "awards", "award_suppliers", "contracts", "parties"]


class ProcurementLakeStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # --- Almacenamiento: un bucket con prefijos por capa -------------------------
        lake = s3.Bucket(
            self,
            "LakeBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.DESTROY,  # proyecto de portafolio: fácil de limpiar
            auto_delete_objects=True,
            lifecycle_rules=[
                s3.LifecycleRule(prefix="athena-results/", expiration=Duration.days(7)),
                s3.LifecycleRule(
                    prefix="bronze/",
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.INFREQUENT_ACCESS,
                            transition_after=Duration.days(30),
                        )
                    ],
                ),
            ],
        )

        # --- Catálogo -----------------------------------------------------------------
        silver_db = glue.CfnDatabase(
            self,
            "SilverDb",
            catalog_id=self.account,
            database_input=glue.CfnDatabase.DatabaseInputProperty(name="peru_procurement_silver"),
        )
        glue.CfnDatabase(
            self,
            "GoldDb",
            catalog_id=self.account,
            database_input=glue.CfnDatabase.DatabaseInputProperty(name="peru_procurement_gold"),
        )

        # --- Rol de Glue con mínimo privilegio sobre el bucket ------------------------
        glue_role = iam.Role(
            self,
            "GlueRole",
            assumed_by=iam.ServicePrincipal("glue.amazonaws.com"),
            managed_policies=[iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSGlueServiceRole")],
        )
        lake.grant_read_write(glue_role)

        # --- Código del job: script + paquete ocds_pipeline (zip) ---------------------
        script = assets.Asset(self, "GlueScript", path=str(ROOT / "glue" / "bronze_to_silver.py"))
        package = assets.Asset(  # CDK comprime la carpeta en un .zip que Glue importa
            self,
            "PipelinePackage",
            path=str(ROOT / "src"),
            exclude=["**/__pycache__", "*.egg-info"],
        )
        script.grant_read(glue_role)
        package.grant_read(glue_role)

        job = glue.CfnJob(
            self,
            "BronzeToSilverJob",
            name="peru-procurement-bronze-to-silver",
            role=glue_role.role_arn,
            glue_version="5.0",
            worker_type="G.1X",
            number_of_workers=2,
            timeout=60,
            command=glue.CfnJob.JobCommandProperty(
                name="glueetl", python_version="3", script_location=script.s3_object_url
            ),
            # --bronze_path no tiene valor por defecto a propósito: cada corrida debe
            # indicar el archivo exacto de la ingesta, para no reprocesar ni duplicar días.
            default_arguments={
                "--extra-py-files": package.s3_object_url,
                "--silver_path": f"s3://{lake.bucket_name}/silver/ocds",
                "--enable-metrics": "true",
                "--job-language": "python",
            },
        )

        crawler = glue.CfnCrawler(
            self,
            "SilverCrawler",
            name="peru-procurement-silver-crawler",
            role=glue_role.role_arn,
            database_name="peru_procurement_silver",
            targets=glue.CfnCrawler.TargetsProperty(
                s3_targets=[
                    glue.CfnCrawler.S3TargetProperty(path=f"s3://{lake.bucket_name}/silver/ocds/{t}/")
                    for t in SILVER_TABLES
                ]
            ),
            schema_change_policy=glue.CfnCrawler.SchemaChangePolicyProperty(
                update_behavior="UPDATE_IN_DATABASE", delete_behavior="LOG"
            ),
        )
        crawler.add_dependency(silver_db)

        # --- Athena con límite de bytes escaneados por consulta (control de costos) -----
        athena.CfnWorkGroup(
            self,
            "WorkGroup",
            name="peru-procurement",
            recursive_delete_option=True,
            work_group_configuration=athena.CfnWorkGroup.WorkGroupConfigurationProperty(
                enforce_work_group_configuration=True,
                bytes_scanned_cutoff_per_query=10 * 1024**3,  # 10 GB
                result_configuration=athena.CfnWorkGroup.ResultConfigurationProperty(
                    output_location=f"s3://{lake.bucket_name}/athena-results/"
                ),
            ),
        )

        CfnOutput(self, "LakeBucketName", value=lake.bucket_name)
        CfnOutput(self, "GlueJobName", value=job.name)
        CfnOutput(self, "CrawlerName", value=crawler.name)
