-- Read-only inventory for a pinned snapshot. No prices, headlines or signals.
WITH cert AS (
  SELECT count(*) AS approved_sz_days, max(trade_date) AS last_approved_sz_day
  FROM trusted.decisions
  WHERE status = 'approved' AND rule = 'sz-a-ohlc-v1'
)
SELECT q.snapshot_id, q.audit_snapshot, q.stale AS audit_stale,
       c.api, c.name, o.owner, o.available, o.date_key,
       c.first_period, c.last_period, c.row_count AS raw_rows,
       c.pending_tasks, o.through_day AS planned_through, o.written AS rolling_written,
       o.blocker, q.audit_flags, q.audit_risks,
       CASE WHEN c.api = 'daily' THEN cert.approved_sz_days END AS approved_sz_days,
       CASE WHEN c.api = 'daily' THEN cert.last_approved_sz_day END AS last_approved_sz_day
FROM meta.coverage c
JOIN meta.operations o USING (api)
JOIN quality.status q USING (api)
CROSS JOIN cert
ORDER BY c.api
