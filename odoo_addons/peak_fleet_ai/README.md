# PEAK Fleet module

The route price records in `data/fleet_route_pricing_data.xml` are development
examples for three routes and five vehicle classes. Replace them with approved
commercial tariffs before using the database for quotations.

`fleet.route.pricing.get_trip_snapshot_vals()` is the BR-15 integration helper
for PEAK-12. A trip creator can pass its returned values to `fleet.trip.create()`
to retain the agreed route and pricing values when the master price changes.
