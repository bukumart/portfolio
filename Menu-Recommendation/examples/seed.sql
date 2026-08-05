INSERT INTO tenants (tenant_id, display_name) VALUES ('demo', 'Demo Restaurant');

INSERT INTO purchase_events
    (tenant_id, order_id, occurred_at, location_id, item_id, quantity, net_amount, customer_key)
VALUES
    ('demo', 'o-1001', now() - interval '3 days', 'central', 'noodle', 2, 18.00, 'cust_7f3a'),
    ('demo', 'o-1002', now() - interval '2 days', 'central', 'noodle', 1, 9.00, 'cust_7f3a'),
    ('demo', 'o-1003', now() - interval '1 day',  'central', 'tea',    2, 6.00, 'cust_7f3a'),
    ('demo', 'o-1004', now() - interval '6 hours','central', 'tea',   1, 3.00, 'cust_7f3a');

