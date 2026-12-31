# -*- coding: utf-8 -*-
{
    "name": "PEAK Fleet & Transport AI",
    "version": "20.0.1.0.0",
    "category": "Services/Fleet",
    "summary": "Quan ly Dieu hanh Nha xe Dich vu & Doi xe Tich hop AI Agent",
    "description": (
        "Custom Odoo Community module for contract passenger transport "
        "dispatching, trip anti-overlap locking, driver chat/vision expense "
        "capture, cash reconciliation, and trip P&L settlement."
    ),
    "author": "Nhom PEAK",
    "license": "LGPL-3",
    "depends": [
        "fleet",
        "hr_fleet",
        "maintenance",
        "hr",
        "hr_holidays",
        "hr_expense",
        "crm",
        "sale_management",
        "account",
        "mail",
    ],
    "data": [
        "security/fleet_security.xml",
        "security/ir.access.csv",
        "data/fleet_sequence_data.xml",
        "data/fleet_ai_sequence_data.xml",
        "data/fleet_route_pricing_data.xml",
        "data/mail_template_reassign.xml",
        "data/mail_template_handover.xml",
        "views/fleet_trip_checklist_views.xml",
        "views/fleet_trip_views.xml",
        "views/trip_reassign_wizard_views.xml",
        "views/fleet_route_pricing_views.xml",
        "views/fleet_vehicle_views.xml",
        "views/hr_employee_views.xml",
        "views/maintenance_views.xml",
        "views/fleet_ai_session_views.xml",
        "views/sale_crm_views.xml",
        "report/trip_dispatch_report.xml",
        "data/mail_template_data.xml",
        "data/fleet_trip_demo.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "peak_fleet_ai/static/src/chat_widget/chat_widget.js",
            "peak_fleet_ai/static/src/chat_widget/chat_widget.xml",
            "peak_fleet_ai/static/src/chat_widget/chat_widget.scss",
        ],
    },
    "installable": True,
    "application": True,
}
