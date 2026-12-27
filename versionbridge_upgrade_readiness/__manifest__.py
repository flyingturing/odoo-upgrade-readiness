# -*- coding: utf-8 -*-
{
    "name": "Upgrade Readiness Check by VersionBridge",
    "version": "17.0.1.0.0",
    "category": "Extra Tools",
    "summary": "List custom modules and count well-known upgrade-break patterns",
    "description": """
Upgrade Readiness Check by VersionBridge
========================================

A free, read-only report for Settings administrators. It lists every installed
module that is not an official Odoo module and runs a lightweight static scan
of each custom module's source on disk.

The scan counts a handful of well-known version-break patterns in XML views
and Python models. Hit counts are a quick heuristic, not a full analysis.

This module makes no external network calls, does not phone home, and does
not change your data.

Get a full, verified upgrade analysis and auto-fixes with a free VersionBridge
scan: https://www.versionbridge.com
    """,
    "author": "VersionBridge",
    "maintainer": "VersionBridge",
    "website": "https://www.versionbridge.com",
    "support": "partners@versionbridge.com",
    "license": "LGPL-3",
    "depends": ["base"],
    "data": [
        "security/ir.model.access.csv",
        "views/upgrade_readiness_views.xml",
    ],
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": True,
    "auto_install": False,
}
