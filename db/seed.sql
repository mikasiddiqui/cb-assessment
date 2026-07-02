insert into services (id, name, owner, tier)
values (
  'checkout-api',
  'Checkout API',
  'Payments Platform',
  'tier-1'
)
on conflict (id) do update set
  name = excluded.name,
  owner = excluded.owner,
  tier = excluded.tier;

insert into incidents (id, service_id, title, severity, status, summary, started_at)
values (
  'inc-2026-07-02-checkout-errors',
  'checkout-api',
  'Elevated checkout 5xx errors',
  'sev2',
  'investigating',
  'Checkout API error rate increased after the latest production deployment, causing checkout failures for some payment attempts. Initial symptoms point to payment authorization timeouts and elevated HTTP 502 responses.',
  '2026-07-02 01:40:00+00'
)
on conflict (id) do update set
  service_id = excluded.service_id,
  title = excluded.title,
  severity = excluded.severity,
  status = excluded.status,
  summary = excluded.summary,
  started_at = excluded.started_at;

insert into deployments (id, service_id, version, environment, status, summary, deployed_at)
values (
  'dep-2026-07-02-checkout-v2-18-4',
  'checkout-api',
  'v2.18.4',
  'production',
  'completed',
  'Released payment retry changes and updated gateway timeout handling for Checkout API.',
  '2026-07-02 01:15:00+00'
)
on conflict (id) do update set
  service_id = excluded.service_id,
  version = excluded.version,
  environment = excluded.environment,
  status = excluded.status,
  summary = excluded.summary,
  deployed_at = excluded.deployed_at;

insert into tickets (id, service_id, customer, priority, status, title, body, created_at)
values (
  'tick-1042',
  'checkout-api',
  'Acme Retail',
  'high',
  'open',
  'Checkout failures during card payment',
  'Customers are seeing checkout failures when submitting card payments. Several attempts returned "payment authorization timed out" after the checkout page submitted successfully.',
  '2026-07-02 01:55:00+00'
)
on conflict (id) do update set
  service_id = excluded.service_id,
  customer = excluded.customer,
  priority = excluded.priority,
  status = excluded.status,
  title = excluded.title,
  body = excluded.body,
  created_at = excluded.created_at;

insert into knowledge_docs (id, service_id, doc_type, title, body, tags, updated_at)
values (
  'kb-checkout-5xx-runbook',
  'checkout-api',
  'runbook',
  'Checkout API 5xx triage runbook',
  'For Checkout API 5xx spikes, first compare the incident start time to recent production deployments. Check gateway timeout metrics, payment authorization latency, and the retry queue. If customer impact is reported, correlate open tickets with the incident window before recommending rollback.',
  array['checkout', '5xx', 'runbook', 'payments'],
  '2026-06-28 12:00:00+00'
)
on conflict (id) do update set
  service_id = excluded.service_id,
  doc_type = excluded.doc_type,
  title = excluded.title,
  body = excluded.body,
  tags = excluded.tags,
  updated_at = excluded.updated_at;
