-- Insight Agent 两套业务场景测试表与数据。
-- 可重复执行；目标库由项目 DATABASE_URL 指定。
USE customer_service;

CREATE TABLE IF NOT EXISTS categories (
    category_id VARCHAR(16) PRIMARY KEY,
    parent_id VARCHAR(16) NULL,
    category_name VARCHAR(100) NOT NULL,
    CONSTRAINT fk_categories_parent FOREIGN KEY (parent_id) REFERENCES categories(category_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS products (
    product_id VARCHAR(16) PRIMARY KEY,
    category_id VARCHAR(16) NOT NULL,
    product_name VARCHAR(100) NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    status VARCHAR(16) NOT NULL,
    created_at DATE NOT NULL,
    INDEX idx_products_category_status (category_id, status),
    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories(category_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS search_impressions (
    event_date DATE NOT NULL,
    query VARCHAR(100) NOT NULL,
    product_id VARCHAR(16) NOT NULL,
    impressions INT NOT NULL,
    position INT NOT NULL,
    PRIMARY KEY (event_date, query, product_id),
    INDEX idx_impressions_product_date (product_id, event_date),
    CONSTRAINT fk_impressions_product FOREIGN KEY (product_id) REFERENCES products(product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS clicks (
    event_date DATE NOT NULL,
    query VARCHAR(100) NOT NULL,
    product_id VARCHAR(16) NOT NULL,
    clicks INT NOT NULL,
    PRIMARY KEY (event_date, query, product_id),
    INDEX idx_clicks_product_date (product_id, event_date),
    CONSTRAINT fk_clicks_product FOREIGN KEY (product_id) REFERENCES products(product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS conversions (
    event_date DATE NOT NULL,
    product_id VARCHAR(16) NOT NULL,
    orders INT NOT NULL,
    revenue DECIMAL(12,2) NOT NULL,
    PRIMARY KEY (event_date, product_id),
    INDEX idx_conversions_product_date (product_id, event_date),
    CONSTRAINT fk_conversions_product FOREIGN KEY (product_id) REFERENCES products(product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS demo_users (
    user_id VARCHAR(16) PRIMARY KEY,
    register_date DATE NOT NULL,
    region VARCHAR(32) NOT NULL,
    source_channel VARCHAR(32) NOT NULL,
    user_segment VARCHAR(32) NOT NULL,
    INDEX idx_demo_users_channel_segment (source_channel, user_segment)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS visit_events (
    event_id VARCHAR(16) PRIMARY KEY,
    user_id VARCHAR(16) NOT NULL,
    event_time DATETIME NOT NULL,
    page VARCHAR(64) NOT NULL,
    device VARCHAR(32) NOT NULL,
    INDEX idx_visits_user_time (user_id, event_time),
    INDEX idx_visits_device_time (device, event_time),
    CONSTRAINT fk_visits_user FOREIGN KEY (user_id) REFERENCES demo_users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS cart_events (
    event_id VARCHAR(16) PRIMARY KEY,
    user_id VARCHAR(16) NOT NULL,
    product_id VARCHAR(16) NOT NULL,
    event_time DATETIME NOT NULL,
    quantity INT NOT NULL,
    INDEX idx_cart_user_time (user_id, event_time),
    CONSTRAINT fk_cart_user FOREIGN KEY (user_id) REFERENCES demo_users(user_id),
    CONSTRAINT fk_cart_product FOREIGN KEY (product_id) REFERENCES products(product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS order_events (
    order_id VARCHAR(16) PRIMARY KEY,
    user_id VARCHAR(16) NOT NULL,
    order_time DATETIME NOT NULL,
    amount DECIMAL(12,2) NOT NULL,
    order_status VARCHAR(32) NOT NULL,
    INDEX idx_orders_user_time (user_id, order_time),
    INDEX idx_orders_status_time (order_status, order_time),
    CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES demo_users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO categories (category_id, parent_id, category_name) VALUES
('C01', NULL, '运动鞋'), ('C02', NULL, '运动服饰') AS new
ON DUPLICATE KEY UPDATE parent_id=new.parent_id, category_name=new.category_name;

INSERT INTO products (product_id, category_id, product_name, price, status, created_at) VALUES
('P001','C01','轻量跑鞋',399.00,'active','2026-01-05'),
('P002','C01','缓震跑鞋',599.00,'active','2026-01-07'),
('P003','C02','速干T恤',129.00,'active','2026-02-01'),
('P004','C02','运动外套',329.00,'active','2026-02-10') AS new
ON DUPLICATE KEY UPDATE category_id=new.category_id, product_name=new.product_name,
price=new.price, status=new.status, created_at=new.created_at;

INSERT INTO search_impressions (event_date, query, product_id, impressions, position) VALUES
('2026-06-01','跑鞋','P001',10000,2), ('2026-06-01','跑鞋','P002',8000,4),
('2026-07-01','跑鞋','P001',16000,2), ('2026-07-01','跑鞋','P002',12000,3),
('2026-07-01','运动上衣','P003',9000,5), ('2026-07-01','运动上衣','P004',7000,7) AS new
ON DUPLICATE KEY UPDATE impressions=new.impressions, position=new.position;

INSERT INTO clicks (event_date, query, product_id, clicks) VALUES
('2026-06-01','跑鞋','P001',1200), ('2026-06-01','跑鞋','P002',800),
('2026-07-01','跑鞋','P001',1280), ('2026-07-01','跑鞋','P002',720),
('2026-07-01','运动上衣','P003',540), ('2026-07-01','运动上衣','P004',280) AS new
ON DUPLICATE KEY UPDATE clicks=new.clicks;

INSERT INTO conversions (event_date, product_id, orders, revenue) VALUES
('2026-06-01','P001',180,71820.00), ('2026-06-01','P002',96,57504.00),
('2026-07-01','P001',154,61446.00), ('2026-07-01','P002',70,41930.00),
('2026-07-01','P003',54,6966.00), ('2026-07-01','P004',18,5922.00) AS new
ON DUPLICATE KEY UPDATE orders=new.orders, revenue=new.revenue;

INSERT INTO demo_users (user_id, register_date, region, source_channel, user_segment) VALUES
('U001','2026-07-01','华东','search','new'), ('U002','2026-07-02','华南','social','new'),
('U003','2026-06-10','华北','direct','returning'), ('U004','2026-07-03','华东','social','new') AS new
ON DUPLICATE KEY UPDATE register_date=new.register_date, region=new.region,
source_channel=new.source_channel, user_segment=new.user_segment;

INSERT INTO visit_events (event_id, user_id, event_time, page, device) VALUES
('V001','U001','2026-07-10 09:00:00','landing','mobile'),
('V002','U002','2026-07-10 10:00:00','landing','mobile'),
('V003','U003','2026-07-10 11:00:00','product','desktop'),
('V004','U004','2026-07-10 12:00:00','landing','mobile') AS new
ON DUPLICATE KEY UPDATE user_id=new.user_id, event_time=new.event_time,
page=new.page, device=new.device;

INSERT INTO cart_events (event_id, user_id, product_id, event_time, quantity) VALUES
('C001','U001','P001','2026-07-10 09:05:00',1),
('C002','U003','P002','2026-07-10 11:05:00',1) AS new
ON DUPLICATE KEY UPDATE user_id=new.user_id, product_id=new.product_id,
event_time=new.event_time, quantity=new.quantity;

INSERT INTO order_events (order_id, user_id, order_time, amount, order_status) VALUES
('O001','U003','2026-07-10 11:10:00',599.00,'paid') AS new
ON DUPLICATE KEY UPDATE user_id=new.user_id, order_time=new.order_time,
amount=new.amount, order_status=new.order_status;

CREATE OR REPLACE VIEW v_catalog_funnel AS
SELECT i.event_date, i.query, i.product_id, p.product_name, i.impressions,
       COALESCE(c.clicks, 0) AS clicks, COALESCE(cv.orders, 0) AS orders,
       ROUND(COALESCE(c.clicks, 0) / NULLIF(i.impressions, 0) * 100, 2) AS ctr_pct,
       ROUND(COALESCE(cv.orders, 0) / NULLIF(c.clicks, 0) * 100, 2) AS conversion_pct,
       COALESCE(cv.revenue, 0) AS revenue
FROM search_impressions i
JOIN products p ON p.product_id = i.product_id
LEFT JOIN clicks c ON c.event_date=i.event_date AND c.query=i.query AND c.product_id=i.product_id
LEFT JOIN conversions cv ON cv.event_date=i.event_date AND cv.product_id=i.product_id;

CREATE OR REPLACE VIEW v_customer_funnel AS
SELECT u.user_id, u.region, u.source_channel, u.user_segment,
       COUNT(DISTINCT v.event_id) AS visits,
       COUNT(DISTINCT c.event_id) AS cart_events,
       COUNT(DISTINCT o.order_id) AS orders,
       COALESCE(SUM(o.amount), 0) AS paid_amount
FROM demo_users u
LEFT JOIN visit_events v ON v.user_id=u.user_id
LEFT JOIN cart_events c ON c.user_id=u.user_id
LEFT JOIN order_events o ON o.user_id=u.user_id AND o.order_status='paid'
GROUP BY u.user_id, u.region, u.source_channel, u.user_segment;
