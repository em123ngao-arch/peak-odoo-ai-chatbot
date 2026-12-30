from . import test_gemini_client_mock

try:
    import odoo  # noqa: F401
except ImportError:
    odoo = None

if odoo is not None:
    from . import test_fleet_trip
    from . import test_dispatch_suggest
    from . import test_maintenance_lock
    from . import test_trip_reassign
    from . import test_pricing_vehicle
    from . import test_security_checklist
    from . import test_poc_04_concurrency
    from . import test_ai_session_and_chat
    from . import test_sale_deposit
    from . import test_ai_orchestrator_mock
