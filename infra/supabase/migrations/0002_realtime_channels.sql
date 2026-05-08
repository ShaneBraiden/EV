-- Enable Postgres logical-replication-driven Realtime for the telemetry tables.

begin;

-- Make the telemetry tables visible to Realtime.
do $$
declare
    rec record;
begin
    for rec in
        select tbl from (values
            ('axiom_w.tyre_snapshot'),
            ('axiom_w.aero_snapshot'),
            ('axiom_w.range_snapshot'),
            ('axiom_w.heartbeat')
        ) as t(tbl)
    loop
        execute format('alter publication supabase_realtime add table %s;', rec.tbl);
    end loop;
end $$;

commit;
