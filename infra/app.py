#!/usr/bin/env python3
import aws_cdk as cdk

from stack import ProcurementLakeStack

app = cdk.App()
ProcurementLakeStack(
    app,
    "PeruProcurementLake",
    description="Lakehouse de contrataciones públicas del Perú (proyecto de portafolio)",
)
cdk.Tags.of(app).add("project", "peru-procurement-data-pipeline")
app.synth()
