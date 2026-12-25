-- =====================================================================
-- IT Support Copilot - test data
-- Run in pgAdmin 4: Query Tool on the "it_support" database (F5 to run).
-- Safe to re-run: it drops and recreates the four tables.
-- All dates are relative to today, so the data never looks stale.
-- =====================================================================

DROP TABLE IF EXISTS tickets, assets, software_licenses, employees CASCADE;

-- ---------------------------------------------------------------- tables
CREATE TABLE employees (
    id          SERIAL PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE,
    department  TEXT NOT NULL,
    location    TEXT NOT NULL,
    job_title   TEXT NOT NULL,
    start_date  DATE NOT NULL
);

CREATE TABLE assets (
    id             SERIAL PRIMARY KEY,
    asset_tag      TEXT NOT NULL UNIQUE,
    asset_type     TEXT NOT NULL,
    model          TEXT NOT NULL,
    serial_number  TEXT NOT NULL,
    status         TEXT NOT NULL,
    purchase_date  DATE NOT NULL,
    warranty_end   DATE NOT NULL,
    assigned_to    INTEGER REFERENCES employees(id)
);

CREATE TABLE tickets (
    id                   SERIAL PRIMARY KEY,
    title                TEXT NOT NULL,
    description          TEXT NOT NULL,
    category             TEXT NOT NULL,
    priority             TEXT NOT NULL,
    status               TEXT NOT NULL,
    requester_id         INTEGER NOT NULL REFERENCES employees(id),
    assigned_technician  TEXT,
    created_at           TIMESTAMP NOT NULL,
    resolved_at          TIMESTAMP
);
ALTER SEQUENCE tickets_id_seq RESTART WITH 1001;

CREATE TABLE software_licenses (
    id             SERIAL PRIMARY KEY,
    product        TEXT NOT NULL,
    vendor         TEXT NOT NULL,
    seats_total    INTEGER NOT NULL,
    seats_used     INTEGER NOT NULL,
    renewal_date   DATE NOT NULL,
    cost_per_seat  NUMERIC(10,2) NOT NULL
);

-- ------------------------------------------------ column descriptions
-- The copilot reads these comments to learn what the columns mean and
-- which values exist, so write them for a reader who has never seen the data.
COMMENT ON COLUMN employees.department  IS 'Finance, Marketing, Engineering, HR, Sales, Operations, Customer Support or Legal';
COMMENT ON COLUMN employees.location    IS 'Office city: Sydney, Melbourne, Brisbane or Perth';
COMMENT ON COLUMN assets.asset_type     IS 'Laptop, Monitor, Phone or Dock';
COMMENT ON COLUMN assets.status         IS 'In Use, In Stock, In Repair or Retired';
COMMENT ON COLUMN assets.warranty_end   IS 'Date the manufacturer warranty expires';
COMMENT ON COLUMN assets.assigned_to    IS 'employees.id of the current owner; NULL when the asset is in stock or retired';
COMMENT ON COLUMN tickets.category      IS 'VPN, Password, Software, Hardware, Network, Email or Access';
COMMENT ON COLUMN tickets.priority      IS 'P1 (outage, most urgent), P2 (one user blocked) or P3 (general request)';
COMMENT ON COLUMN tickets.status        IS 'Open (not started), In Progress, Waiting on User, Resolved or Closed. A ticket is "still open" when status is not Resolved and not Closed';
COMMENT ON COLUMN tickets.requester_id  IS 'employees.id of the person who raised the ticket';
COMMENT ON COLUMN tickets.assigned_technician IS 'Name of the IT technician working on it; NULL when unassigned';
COMMENT ON COLUMN tickets.resolved_at   IS 'When the ticket was resolved; NULL while unresolved';
COMMENT ON COLUMN software_licenses.seats_total IS 'Number of seats purchased';
COMMENT ON COLUMN software_licenses.seats_used  IS 'Number of seats currently assigned to people';
COMMENT ON COLUMN software_licenses.cost_per_seat IS 'Cost per seat per month in AUD';

-- --------------------------------------------------------- employees
INSERT INTO employees (full_name, email, department, location, job_title, start_date) VALUES
('Priya Sharma',     'priya.sharma@novaretail.example',     'Finance',          'Sydney',    'Financial Analyst',    CURRENT_DATE - 1500),
('Liam O''Connor',   'liam.oconnor@novaretail.example',     'Marketing',        'Melbourne', 'Marketing Manager',    CURRENT_DATE - 2300),
('Aisha Khan',       'aisha.khan@novaretail.example',       'Engineering',      'Sydney',    'Software Engineer',    CURRENT_DATE - 900),
('Daniel Kim',       'daniel.kim@novaretail.example',       'Engineering',      'Brisbane',  'DevOps Engineer',      CURRENT_DATE - 1200),
('Sofia Rossi',      'sofia.rossi@novaretail.example',      'HR',               'Melbourne', 'HR Business Partner',  CURRENT_DATE - 700),
('Marcus Johnson',   'marcus.johnson@novaretail.example',   'Sales',            'Sydney',    'Account Executive',    CURRENT_DATE - 400),
('Emily Chen',       'emily.chen@novaretail.example',       'Sales',            'Perth',     'Sales Lead',           CURRENT_DATE - 1800),
('Noah Williams',    'noah.williams@novaretail.example',    'Operations',       'Brisbane',  'Operations Coordinator', CURRENT_DATE - 300),
('Fatima Al-Sayed',  'fatima.alsayed@novaretail.example',   'Finance',          'Sydney',    'Accountant',           CURRENT_DATE - 2000),
('Oliver Brown',     'oliver.brown@novaretail.example',     'Customer Support', 'Melbourne', 'Support Agent',        CURRENT_DATE - 200),
('Grace Taylor',     'grace.taylor@novaretail.example',     'Legal',            'Sydney',    'Legal Counsel',        CURRENT_DATE - 1100),
('Hiroshi Tanaka',   'hiroshi.tanaka@novaretail.example',   'Engineering',      'Perth',     'QA Engineer',          CURRENT_DATE - 500);

-- ------------------------------------------------------------ assets
INSERT INTO assets (asset_tag, asset_type, model, serial_number, status, purchase_date, warranty_end, assigned_to) VALUES
('LT-0001', 'Laptop',  'Dell Latitude 7440',      'DL7440A1', 'In Use',    CURRENT_DATE - 700, CURRENT_DATE + 395, 1),
('LT-0002', 'Laptop',  'MacBook Pro 14"',         'MBP14B2',  'In Use',    CURRENT_DATE - 650, CURRENT_DATE + 445, 2),
('LT-0003', 'Laptop',  'Dell Latitude 7440',      'DL7440C3', 'In Use',    CURRENT_DATE - 500, CURRENT_DATE + 595, 3),
('LT-0004', 'Laptop',  'ThinkPad X1 Carbon',      'TPX1D4',   'In Use',    CURRENT_DATE - 1000, CURRENT_DATE + 60, 4),
('LT-0005', 'Laptop',  'MacBook Air M2',          'MBA2E5',   'In Use',    CURRENT_DATE - 600, CURRENT_DATE + 495, 5),
('LT-0006', 'Laptop',  'Dell Latitude 5440',      'DL5440F6', 'In Repair', CURRENT_DATE - 900, CURRENT_DATE + 195, 6),
('LT-0007', 'Laptop',  'ThinkPad T14',            'TPT14G7',  'In Use',    CURRENT_DATE - 1050, CURRENT_DATE + 45, 7),
('LT-0008', 'Laptop',  'Dell Latitude 5440',      'DL5440H8', 'In Use',    CURRENT_DATE - 300, CURRENT_DATE + 795, 8),
('LT-0009', 'Laptop',  'MacBook Pro 14"',         'MBP14I9',  'In Use',    CURRENT_DATE - 800, CURRENT_DATE + 295, 9),
('LT-0010', 'Laptop',  'Dell Latitude 5440',      'DL5440J10','In Stock',  CURRENT_DATE - 100, CURRENT_DATE + 995, NULL),
('LT-0011', 'Laptop',  'ThinkPad T14',            'TPT14K11', 'In Stock',  CURRENT_DATE - 120, CURRENT_DATE + 975, NULL),
('LT-0012', 'Laptop',  'Dell Latitude 7420',      'DL7420L12','Retired',   CURRENT_DATE - 1600, CURRENT_DATE - 505, NULL),
('MN-0001', 'Monitor', 'Dell U2723QE 27"',        'DU27M1',   'In Use',    CURRENT_DATE - 650, CURRENT_DATE + 445, 3),
('MN-0002', 'Monitor', 'LG 27UP850 27"',          'LG27M2',   'In Use',    CURRENT_DATE - 400, CURRENT_DATE + 695, 1),
('PH-0001', 'Phone',   'iPhone 14',               'IP14P1',   'In Use',    CURRENT_DATE - 500, CURRENT_DATE + 230, 6),
('PH-0002', 'Phone',   'Samsung Galaxy S23',      'SGS23P2',  'In Use',    CURRENT_DATE - 450, CURRENT_DATE + 280, 7),
('DK-0001', 'Dock',    'Dell WD22TB4',            'DWD22D1',  'In Use',    CURRENT_DATE - 650, CURRENT_DATE + 445, 3),
('DK-0002', 'Dock',    'Lenovo ThinkPad Thunderbolt 4', 'LTB4D2', 'In Stock', CURRENT_DATE - 200, CURRENT_DATE + 895, NULL);

-- ----------------------------------------------------------- tickets
-- columns: title, description, category, priority, status, requester_id, technician, created, resolved
INSERT INTO tickets (title, description, category, priority, status, requester_id, assigned_technician, created_at, resolved_at) VALUES
('VPN keeps disconnecting',            'VPN drops every 10 minutes when working from home.',            'VPN',      'P2', 'In Progress',      1,  'Ben Carter',  now() - interval '2 days',  NULL),
('Cannot reset password',              'Self-service portal says my account is locked.',                'Password', 'P2', 'Open',             6,  NULL,          now() - interval '1 day',   NULL),
('Outlook not syncing',                'New emails do not arrive on the phone app.',                    'Email',    'P3', 'Open',             2,  NULL,          now() - interval '3 days',  NULL),
('Laptop will not boot',               'Black screen after the latest update.',                         'Hardware', 'P2', 'In Progress',      6,  'Maya Singh',  now() - interval '4 days',  NULL),
('Request Adobe Acrobat licence',      'Need Acrobat Pro to sign contracts.',                           'Software', 'P3', 'Waiting on User',  11, 'Ben Carter',  now() - interval '6 days',  NULL),
('Office Wi-Fi very slow',             'Level 3 Wi-Fi drops below 5 Mbps in the afternoon.',            'Network',  'P1', 'In Progress',      3,  'Tom Nguyen',  now() - interval '5 hours', NULL),
('Access to finance shared drive',     'Need read access to the FY planning folder.',                   'Access',   'P3', 'Open',             9,  NULL,          now() - interval '2 days',  NULL),
('MFA prompt not arriving',            'No push notification on my new phone.',                         'Password', 'P2', 'Open',             10, NULL,          now() - interval '6 hours', NULL),
('Teams camera not detected',          'External webcam is not found in Teams.',                        'Software', 'P3', 'Waiting on User',  5,  'Maya Singh',  now() - interval '7 days',  NULL),
('Monitor flickering',                 'Second monitor flickers when docked.',                          'Hardware', 'P3', 'Open',             3,  NULL,          now() - interval '8 days',  NULL),
('Cannot print to level 2 printer',    'Printer shows offline for everyone on my team.',                'Network',  'P2', 'In Progress',      8,  'Tom Nguyen',  now() - interval '1 day',   NULL),
('VPN client will not install',        'Software Center shows error 0x80070005.',                       'VPN',      'P3', 'Open',             12, NULL,          now() - interval '9 days',  NULL),
('Shared mailbox missing',             'Support shared mailbox disappeared from Outlook.',              'Email',    'P2', 'Open',             10, NULL,          now() - interval '12 hours',NULL),
('Install Docker Desktop',             'Need Docker for local development.',                            'Software', 'P3', 'In Progress',      4,  'Ben Carter',  now() - interval '3 days',  NULL),
('Laptop battery swelling',            'Battery is bulging and the trackpad is lifting.',               'Hardware', 'P1', 'In Progress',      7,  'Maya Singh',  now() - interval '3 hours', NULL),
('VPN timeout on login',               'VPN login times out after MFA approval.',                       'VPN',      'P2', 'Resolved',         3,  'Ben Carter',  now() - interval '10 days', now() - interval '9 days'),
('Forgot password',                    'Locked out after holiday.',                                     'Password', 'P3', 'Closed',           9,  'Maya Singh',  now() - interval '20 days', now() - interval '20 days'),
('New starter laptop setup',           'Prepare a laptop for the new sales hire.',                      'Hardware', 'P3', 'Closed',           6,  'Tom Nguyen',  now() - interval '30 days', now() - interval '27 days'),
('Zoom licence request',               'Need a Zoom Business seat.',                                    'Software', 'P3', 'Closed',           5,  'Ben Carter',  now() - interval '25 days', now() - interval '24 days'),
('Email attachment blocked',           'Cannot send .zip files to a customer.',                         'Email',    'P3', 'Resolved',         2,  'Tom Nguyen',  now() - interval '5 days',  now() - interval '4 days'),
('Wi-Fi cannot connect on level 1',    'Laptop does not see the corporate SSID.',                       'Network',  'P2', 'Closed',           8,  'Tom Nguyen',  now() - interval '40 days', now() - interval '39 days'),
('Access to CRM reports',              'Need read access to the Salesforce reports folder.',            'Access',   'P3', 'Closed',           7,  'Maya Singh',  now() - interval '35 days', now() - interval '33 days'),
('VPN slow in Perth',                  'Very slow file transfers over VPN from the Perth office.',      'VPN',      'P2', 'Resolved',         12, 'Ben Carter',  now() - interval '14 days', now() - interval '12 days'),
('Replace broken keyboard',            'Several keys stopped working.',                                 'Hardware', 'P3', 'Closed',           1,  'Tom Nguyen',  now() - interval '50 days', now() - interval '47 days'),
('Password expiry reminder not sent',  'Never received the 14-day expiry email.',                       'Password', 'P3', 'Closed',           11, 'Maya Singh',  now() - interval '60 days', now() - interval '58 days'),
('Install Python 3.12',                'Need Python for data analysis.',                                'Software', 'P3', 'Resolved',         9,  'Ben Carter',  now() - interval '6 days',  now() - interval '5 days'),
('Phone cannot join corporate Wi-Fi',  'Certificate error when connecting.',                            'Network',  'P3', 'Closed',           7,  'Tom Nguyen',  now() - interval '45 days', now() - interval '44 days'),
('Calendar invites duplicated',        'Every meeting invite arrives twice.',                           'Email',    'P3', 'Open',             1,  NULL,          now() - interval '4 days',  NULL),
('VPN blocked after travel',           'Cannot connect to VPN from overseas hotel.',                    'VPN',      'P2', 'Open',             2,  NULL,          now() - interval '8 hours', NULL),
('Request access to GitHub org',       'Joined the team, need repo access.',                            'Access',   'P3', 'Closed',           12, 'Ben Carter',  now() - interval '22 days', now() - interval '21 days');

-- -------------------------------------------------- software licences
INSERT INTO software_licenses (product, vendor, seats_total, seats_used, renewal_date, cost_per_seat) VALUES
('Microsoft 365 E3',      'Microsoft',   500, 472, CURRENT_DATE + 60,  36.00),
('Adobe Creative Cloud',  'Adobe',        40,  38, CURRENT_DATE + 25,  89.99),
('Salesforce Sales Cloud','Salesforce',   60,  55, CURRENT_DATE + 150, 165.00),
('Slack Business+',       'Slack',       500, 410, CURRENT_DATE + 200, 12.50),
('Zoom Business',         'Zoom',        150, 120, CURRENT_DATE + 90,  21.99),
('Jira Software',         'Atlassian',   200, 187, CURRENT_DATE + 15,  8.15),
('1Password Business',    '1Password',   500, 495, CURRENT_DATE + 300, 7.99);

-- Quick check: this should return 12, 18, 30, 7
SELECT (SELECT count(*) FROM employees)         AS employees,
       (SELECT count(*) FROM assets)            AS assets,
       (SELECT count(*) FROM tickets)           AS tickets,
       (SELECT count(*) FROM software_licenses) AS software_licenses;
