-- Makes a second, big database with 200,000 products. Exactly 20 of them are a telescope.
-- It copies the tables and the categories of your shop database `shopnest`. If your database has another name, change it below.
-- Run it with:   mysql -u root -p < seed/scale-200k.sql
DROP DATABASE IF EXISTS shopnest_scale;
CREATE DATABASE shopnest_scale;
USE shopnest_scale;

CREATE TABLE category LIKE shopnest.category;
CREATE TABLE product LIKE shopnest.product;
INSERT INTO category SELECT * FROM shopnest.category;

SET SESSION cte_max_recursion_depth = 200000;

INSERT INTO product (id, title, description, price, stock, state, image_url, category_id)
WITH RECURSIVE n(i) AS (
    SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 200000
),
picks AS (
    SELECT i, 1 + FLOOR(RAND() * 8) AS a, IF(i MOD 10000 = 0, 13, 1 + FLOOR(RAND() * 12)) AS w, 1 + FLOOR(RAND() * 6) AS u FROM n
),
cats AS (
    SELECT id, ROW_NUMBER() OVER () AS rn FROM category
)
SELECT /*+ NO_MERGE(picks) */
    REPLACE(UUID(), '-', ''),
    CONCAT(ELT(a, 'Red', 'Blue', 'Soft', 'Smart', 'Classic', 'Compact', 'Organic', 'Wireless'), ' ',
           ELT(w, 'Phone', 'Laptop', 'Charger', 'Headphones', 'Watch', 'Backpack', 'Shoes', 'Lamp', 'Perfume', 'Lipstick', 'Mascara', 'Shampoo', 'Telescope')),
    CONCAT('A ', ELT(a, 'red', 'blue', 'soft', 'smart', 'classic', 'compact', 'organic', 'wireless'), ' ',
           ELT(w, 'phone', 'laptop', 'charger', 'headphones', 'watch', 'backpack', 'shoes', 'lamp', 'perfume', 'lipstick', 'mascara', 'shampoo', 'telescope'), ' ',
           ELT(u, 'for everyday use', 'that lasts for years', 'made for busy people', 'with a one year warranty', 'in a gift box', 'at a fair price')),
    ROUND(1 + RAND() * 199, 2),
    FLOOR(RAND() * 100),
    'ACTIVE',
    NULL,
    cats.id
FROM picks JOIN cats ON cats.rn = 1 + (picks.i MOD 24);

SELECT COUNT(*) AS products, SUM(title LIKE '%telescope%') AS telescopes FROM product;
