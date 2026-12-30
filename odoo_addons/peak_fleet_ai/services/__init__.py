from . import gemini_client

try:
    import odoo  # noqa: F401
except ImportError:
    odoo = None

if odoo is not None:
    from . import ai_tools_booking
    from . import ai_orchestrator
