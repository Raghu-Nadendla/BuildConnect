-- BuildConnect Sample / Demonstration Seed Data
-- Cities: Hyderabad, Guntur, Vijayawada, Narasaraopet
-- Demo password for sample customer/supplier/delivery users: Demo@1234
-- Demo password for sample admin user: Admin@BuildConnect2026

USE `buildconnect_db`;
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ---------------------------------------------------------------------------
-- 1. Subscription Plans
-- ---------------------------------------------------------------------------
INSERT INTO `subscription_plans`
(`plan_id`, `plan_name`, `monthly_price`, `commission_percent`, `max_products`, `featured_listing`, `analytics_access`, `description`, `is_active`)
VALUES
(1, 'Free Plan', 0.00, 4.00, 10, 0, 1, 'Starter listing for local material dealers (up to 10 products).', 1),
(2, 'Basic Plan', 499.00, 3.00, 35, 0, 1, 'Standard plan for growing regional suppliers with lower commission.', 1),
(3, 'Professional Plan', 999.00, 2.00, 100, 1, 1, 'Priority search placement, featured supplier badge & full analytics.', 1),
(4, 'Premium Plan', 1999.00, 1.25, 500, 1, 1, 'Top homepage spotlight, lowest simulated commission & unlimited catalog.', 1)
ON DUPLICATE KEY UPDATE
`monthly_price` = VALUES(`monthly_price`),
`commission_percent` = VALUES(`commission_percent`),
`description` = VALUES(`description`);

-- ---------------------------------------------------------------------------
-- 2. 20 Material Categories (Core + ONEXPO Marketplace Expansion)
-- ---------------------------------------------------------------------------
INSERT INTO `categories`
(`category_id`, `name`, `slug`, `description`, `image_path`, `default_unit`, `default_gst_percent`, `display_order`, `is_active`)
VALUES
(1, 'Cement', 'cement', 'OPC 53, OPC 43, PPC and PSC structural cements in 50 kg bags.', 'assets/images/cement.png', 'Bag (50 kg)', 28.00, 1, 1),
(2, 'Sand', 'sand', 'Washed river sand, M-Sand and P-Sand for concreting & plastering.', 'assets/images/sand.png', 'Ton', 5.00, 2, 1),
(3, 'Bricks', 'bricks', 'Kiln-fired red clay bricks and high-strength fly ash bricks.', 'assets/images/bricks.png', '1000 Nos', 12.00, 3, 1),
(4, 'Steel and TMT bars', 'steel-tmt-bars', 'Fe 500D, Fe 550D TMT reinforcement bars & structural I-beams.', 'assets/images/steel.png', 'Ton', 18.00, 4, 1),
(5, 'Aggregates', 'aggregates', 'Crushed granite blue metal jelly in 10mm, 20mm and 40mm sizes.', 'assets/images/aggregates.png', 'Ton', 5.00, 5, 1),
(6, 'Concrete blocks', 'concrete-blocks', 'AAC lightweight blocks and solid/hollow concrete masonry units.', 'assets/images/concrete_blocks.png', 'Piece', 18.00, 6, 1),
(7, 'Tiles', 'tiles', 'Double-charged vitrified, ceramic wall and heavy-duty parking tiles.', 'assets/images/tiles.png', 'Box', 18.00, 7, 1),
(8, 'Plumbing materials', 'plumbing-materials', 'CPVC/UPVC pipes, vitreous china washbasins, mixer taps & tanks.', 'assets/images/plumbing.png', 'Length / Unit', 18.00, 8, 1),
(9, 'Electrical materials', 'electrical-materials', 'FR-LSH copper wires, DIN-rail MCBs, conduits and switchgear.', 'assets/images/electrical.png', 'Coil / Unit', 18.00, 9, 1),
(10, 'Paints', 'paints', 'Interior & exterior emulsions, tile adhesives, epoxy grouts & putty.', 'assets/images/paints.png', 'Litre / Bucket', 18.00, 10, 1),
(11, 'Roofing materials', 'roofing-materials', 'Colour-coated Galvalume sheets, polycarbonate panels and fasteners.', 'assets/images/roofing.png', 'Sheet', 18.00, 11, 1),
(12, 'Waterproofing materials', 'waterproofing-materials', 'Integral liquid waterproofing compounds, elastomeric terrace coatings.', 'assets/images/waterproofing.png', 'Litre / Bag', 18.00, 12, 1),
(13, 'Concrete & Ready-Mix', 'concrete-ready-mix', 'Automated batching plant RMC (M25/M30/M40), RCC pipes & paver blocks.', 'assets/images/ready_mix.png', 'Cu.m / Unit', 18.00, 13, 1),
(14, 'Machines & Machinery', 'machines-machinery', 'Concrete mixers, plate compactors, road rollers & site generators.', 'assets/images/machinery.png', 'Unit', 18.00, 14, 1),
(15, 'Wood & Timber', 'wood-timber', 'Seasoned teak timber, marine-grade BWP plywood & engineered panels.', 'assets/images/wood_timber.png', 'Sheet / Cu.ft', 18.00, 15, 1),
(16, 'Laminates & Surfaces', 'laminates-surfaces', 'Architectural decorative HPL laminates & multi-layer surface sheets.', 'assets/images/laminates.png', 'Sheet (8x4 ft)', 18.00, 16, 1),
(17, 'Glass Profile & Interiors', 'glass-profile-interiors', 'Large-format toughened architectural glass profiles & partition systems.', 'assets/images/glass_profiles.png', 'Sq.Ft', 18.00, 17, 1),
(18, 'Windows, Blinds & Curtains', 'windows-blinds-curtains', 'UPVC double-glazed sliding windows, roller/zebra blinds & motorized tracks.', 'assets/images/windows_blinds.png', 'Sq.Ft / Set', 18.00, 18, 1),
(19, 'Kitchen Quartz & Sinks', 'kitchen-quartz-sinks', 'Engineered kitchen quartz countertops & SS304/quartz kitchen sinks.', 'assets/images/kitchen_quartz.png', 'Sq.Ft / Unit', 18.00, 19, 1),
(20, 'ACP Panels & Hardware', 'acp-panels-hardware', 'Aluminium Composite Panel (ACP) cladding, smart locks & architectural hardware.', 'assets/images/acp_hardware.png', 'Sheet / Set', 18.00, 20, 1)
ON DUPLICATE KEY UPDATE
`name` = VALUES(`name`),
`description` = VALUES(`description`),
`image_path` = VALUES(`image_path`);

-- ---------------------------------------------------------------------------
-- 3. Users (Admin, Customers, Suppliers, Delivery Staff)
-- ---------------------------------------------------------------------------
INSERT INTO `users`
(`user_id`, `full_name`, `email`, `mobile`, `password_hash`, `role`, `is_active`, `email_verified`)
VALUES
(1, 'BuildConnect Administrator', 'admin@buildconnect.in', '9000000001', '$2b$12$3xH.VyfaXuSUlMA.XfgnFO.H4aCNErsQBaKeRHyJa8WQrQcdOzrz6', 'admin', 1, 1),
(2, 'Karthikeya Reddy', 'karthik.customer@buildconnect.in', '9848011223', '$2b$12$h0M881MHWZhJqZq6SpR0zu7MKvvz/xCVLwbZVxOH71DTjilZ/eQQy', 'customer', 1, 1),
(3, 'Lakshmi Narayana', 'lakshmi.builder@buildconnect.in', '9849022334', '$2b$12$h0M881MHWZhJqZq6SpR0zu7MKvvz/xCVLwbZVxOH71DTjilZ/eQQy', 'customer', 1, 1),
(4, 'Srinivas Rao', 'deccan.traders@buildconnect.in', '9848133445', '$2b$12$h0M881MHWZhJqZq6SpR0zu7MKvvz/xCVLwbZVxOH71DTjilZ/eQQy', 'supplier', 1, 1),
(5, 'Venkateswara Rao', 'amaravati.infra@buildconnect.in', '9848244556', '$2b$12$h0M881MHWZhJqZq6SpR0zu7MKvvz/xCVLwbZVxOH71DTjilZ/eQQy', 'supplier', 1, 1),
(6, 'Prakash Naidu', 'krishna.steel@buildconnect.in', '9848355667', '$2b$12$h0M881MHWZhJqZq6SpR0zu7MKvvz/xCVLwbZVxOH71DTjilZ/eQQy', 'supplier', 1, 1),
(7, 'Subba Reddy', 'palnadu.bricks@buildconnect.in', '9848466778', '$2b$12$h0M881MHWZhJqZq6SpR0zu7MKvvz/xCVLwbZVxOH71DTjilZ/eQQy', 'supplier', 1, 1),
(8, 'Mahesh Babu K', 'narasaraopet.tiles@buildconnect.in', '9848577889', '$2b$12$h0M881MHWZhJqZq6SpR0zu7MKvvz/xCVLwbZVxOH71DTjilZ/eQQy', 'supplier', 1, 1),
(9, 'Ramesh Yadav', 'ramesh.delivery@buildconnect.in', '9848688990', '$2b$12$h0M881MHWZhJqZq6SpR0zu7MKvvz/xCVLwbZVxOH71DTjilZ/eQQy', 'delivery_staff', 1, 1),
(10, 'Suresh Goud', 'suresh.delivery@buildconnect.in', '9848799001', '$2b$12$h0M881MHWZhJqZq6SpR0zu7MKvvz/xCVLwbZVxOH71DTjilZ/eQQy', 'delivery_staff', 1, 1),
(11, 'Kiran Kumar', 'kiran.delivery@buildconnect.in', '9848800112', '$2b$12$h0M881MHWZhJqZq6SpR0zu7MKvvz/xCVLwbZVxOH71DTjilZ/eQQy', 'delivery_staff', 1, 1)
ON DUPLICATE KEY UPDATE `email` = VALUES(`email`);

-- ---------------------------------------------------------------------------
-- 4. Customers & Addresses
-- ---------------------------------------------------------------------------
INSERT INTO `customers`
(`customer_id`, `user_id`, `company_or_project_name`, `default_state`, `default_city`, `default_area`, `default_pincode`, `latitude`, `longitude`, `gstin`)
VALUES
(1, 2, 'Reddy Residence G+2 Project', 'Telangana', 'Hyderabad', 'Kukatpally', '500072', 17.484900, 78.413800, NULL),
(2, 3, 'Sri Sai Villas Construction', 'Andhra Pradesh', 'Guntur', 'Brodipet', '522002', 16.306700, 80.436500, '37AABCS1234F1Z5')
ON DUPLICATE KEY UPDATE `company_or_project_name` = VALUES(`company_or_project_name`);

INSERT INTO `addresses`
(`address_id`, `user_id`, `label`, `recipient_name`, `contact_phone`, `address_line1`, `address_line2`, `area`, `city`, `state`, `pincode`, `landmark`, `latitude`, `longitude`, `is_default`)
VALUES
(1, 2, 'Kukatpally Plot 42', 'Karthikeya Reddy', '9848011223', 'Plot 42, Phase III, KPHB Colony', 'Near Forum Sujana Mall', 'Kukatpally', 'Hyderabad', 'Telangana', '500072', 'Opposite JNTU Gate', 17.484900, 78.413800, 1),
(2, 3, 'Guntur Site Office', 'Lakshmi Narayana', '9849022334', 'D.No 5-12-88, 4th Lane', 'Brodipet Main Road', 'Brodipet', 'Guntur', 'Andhra Pradesh', '522002', 'Near Arundelpet Bridge', 16.306700, 80.436500, 1)
ON DUPLICATE KEY UPDATE `label` = VALUES(`label`);

-- ---------------------------------------------------------------------------
-- 5. Suppliers (Hyderabad, Guntur, Vijayawada, Narasaraopet)
-- ---------------------------------------------------------------------------
INSERT INTO `suppliers`
(`supplier_id`, `user_id`, `business_name`, `description`, `gstin`, `pan_number`, `logo_path`, `address_line`, `area`, `city`, `state`, `pincode`, `latitude`, `longitude`, `service_locations`, `working_hours`, `delivery_available`, `base_delivery_charge`, `free_delivery_threshold`, `min_order_amount`, `verification_status`, `verified_by_admin_id`, `verified_at`, `is_featured`, `rating_avg`, `rating_count`)
VALUES
(1, 4, 'Deccan Builders Mart', 'Authorized wholesale distributor for UltraTech, ACC cement, Fe 500D TMT steel and crushed aggregates across Greater Hyderabad.', '36AABCD1111E1Z2', 'AABCD1111E', 'assets/images/default_supplier.png', 'Plot 18, IDA Jeedimetla Industrial Estate', 'Jeedimetla', 'Hyderabad', 'Telangana', '500055', 17.515000, 78.435000, 'Hyderabad, Kukatpally, Miyapur, Madhapur, Secunderabad, Uppal', 'Mon-Sat: 07:30 AM - 07:30 PM', 1, 650.00, 35000.00, 2000.00, 'approved', 1, NOW(), 1, 4.75, 2),
(2, 5, 'Amaravati Infra Supplies', 'Complete grey structure materials including river sand, M-Sand, AAC blocks, OPC cement and waterproofing chemicals in Guntur.', '37AABCA2222F1Z8', 'AABCA2222F', 'assets/images/default_supplier.png', 'Survey 104, Autonagar Phase II', 'Autonagar', 'Guntur', 'Andhra Pradesh', '522001', 16.298000, 80.472000, 'Guntur, Mangalagiri, Tenali, Amaravati, Narasaraopet', 'Mon-Sat: 08:00 AM - 07:00 PM', 1, 500.00, 28000.00, 1500.00, 'approved', 1, NOW(), 1, 4.60, 1),
(3, 6, 'Krishna Steel & Hardware Depot', 'Leading Vijayawada stockist for Vizag Steel TMT, Tata Tiscon, Finolex plumbing pipes, Polycab wires and Galvalume roofing.', '37AABCK3333G1Z4', 'AABCK3333G', 'assets/images/default_supplier.png', '14-2-99, Bhavanipuram Timber & Steel Yard', 'Bhavanipuram', 'Vijayawada', 'Andhra Pradesh', '520012', 16.519300, 80.608500, 'Vijayawada, Gannavaram, Ibrahimpatnam, Guntur, Eluru', 'Mon-Sat: 08:00 AM - 07:30 PM', 1, 600.00, 30000.00, 1500.00, 'approved', 1, NOW(), 1, 4.80, 1),
(4, 7, 'Palnadu Bricks & Aggregates', 'Direct kiln clay bricks, fly ash bricks, 20mm blue metal jelly and tractor-load sand serving Narasaraopet and Palnadu district.', '37AABCP4444H1Z1', 'AABCP4444H', 'assets/images/default_supplier.png', 'Sy No 76, Guntur Road Industrial Corridor', 'Palnadu Road', 'Narasaraopet', 'Andhra Pradesh', '522601', 16.236700, 80.049000, 'Narasaraopet, Sattenapalli, Chilakaluripet, Vinukonda, Guntur', 'Mon-Sun: 07:00 AM - 06:30 PM', 1, 450.00, 20000.00, 1200.00, 'approved', 1, NOW(), 0, 4.40, 1),
(5, 8, 'Narasaraopet Ceramics & Paints', 'Vitrified tiles, Asian Paints emulsions, sanitaryware and waterproofing solutions for residential and commercial projects.', '37AABCN5555J1Z9', 'AABCN5555J', 'assets/images/default_supplier.png', 'Door 9-4-12, Station Road', 'Station Road', 'Narasaraopet', 'Andhra Pradesh', '522601', 16.235200, 80.054500, 'Narasaraopet, Guntur, Piduguralla', 'Mon-Sat: 09:00 AM - 08:00 PM', 1, 400.00, 18000.00, 1000.00, 'pending', NULL, NULL, 0, 0.00, 0)
ON DUPLICATE KEY UPDATE `business_name` = VALUES(`business_name`);

-- Supplier Subscriptions
INSERT INTO `subscriptions`
(`subscription_id`, `supplier_id`, `plan_id`, `status`, `start_date`, `end_date`, `is_simulated`)
VALUES
(1, 1, 4, 'active', DATE_SUB(CURDATE(), INTERVAL 15 DAY), DATE_ADD(CURDATE(), INTERVAL 350 DAY), 1),
(2, 2, 3, 'active', DATE_SUB(CURDATE(), INTERVAL 10 DAY), DATE_ADD(CURDATE(), INTERVAL 355 DAY), 1),
(3, 3, 3, 'active', DATE_SUB(CURDATE(), INTERVAL 20 DAY), DATE_ADD(CURDATE(), INTERVAL 345 DAY), 1),
(4, 4, 2, 'active', DATE_SUB(CURDATE(), INTERVAL 5 DAY), DATE_ADD(CURDATE(), INTERVAL 360 DAY), 1),
(5, 5, 1, 'active', CURDATE(), DATE_ADD(CURDATE(), INTERVAL 365 DAY), 1)
ON DUPLICATE KEY UPDATE `status` = VALUES(`status`);

-- ---------------------------------------------------------------------------
-- 6. Delivery Staff
-- ---------------------------------------------------------------------------
INSERT INTO `delivery_staff`
(`delivery_staff_id`, `user_id`, `supplier_id`, `vehicle_type`, `vehicle_number`, `license_number`, `service_city`, `is_available`)
VALUES
(1, 9, 1, '10-Ton Tipper Truck', 'TS08UB4512', 'TS082019004412', 'Hyderabad', 1),
(2, 10, 2, '6-Ton Eicher Pickup', 'AP07TD8821', 'AP072018009911', 'Guntur', 1),
(3, 11, NULL, '12-Ton Flatbed & Tipper', 'AP16TX5520', 'AP162020007744', 'Vijayawada', 1)
ON DUPLICATE KEY UPDATE `vehicle_number` = VALUES(`vehicle_number`);

-- ---------------------------------------------------------------------------
-- 7. Products (All 12 Categories Represented)
-- ---------------------------------------------------------------------------
INSERT INTO `products`
(`product_id`, `supplier_id`, `category_id`, `sku`, `name`, `brand`, `grade`, `specifications`, `description`, `unit`, `unit_price`, `gst_percent`, `min_order_qty`, `bulk_min_qty`, `bulk_discount_percent`, `image_path`, `is_popular`, `is_active`)
VALUES
(1, 1, 1, 'DBC-CEM-01', 'UltraTech OPC 53 Grade Cement', 'UltraTech', 'OPC 53', 'IS 269 compliant, 50 kg moisture-proof HDPE bag, high early strength for RCC slabs & columns.', 'Fresh batch OPC 53 grade cement ideal for structural concrete, beams, columns and foundations.', 'Bag (50 kg)', 395.00, 28.00, 20.000, 100.000, 6.00, 'assets/images/cement.png', 1, 1),
(2, 1, 4, 'DBC-STL-01', 'Tata Tiscon 550SD TMT Bars (12mm)', 'Tata Tiscon', 'Fe 550D', '12mm diameter, 12m standard length, superior ductility and earthquake resistance.', 'Certified Fe 550D TMT reinforcement steel bars suitable for multi-storey residential & commercial RCC.', 'Ton', 64500.00, 18.00, 1.000, 5.000, 4.50, 'assets/images/steel.png', 1, 1),
(3, 1, 5, 'DBC-AGG-01', '20mm Crushed Granite Blue Metal', 'Deccan Quarry', '20mm Graded', 'Angular crushed granite aggregate, washed and screened for M20-M30 concrete mix.', 'Clean 20mm coarse aggregate delivered via calibrated tipper trucks.', 'Ton', 1150.00, 5.00, 5.000, 25.000, 7.00, 'assets/images/aggregates.png', 1, 1),
(4, 1, 6, 'DBC-BLK-01', 'Ultratech Xtralite AAC Blocks (600x200x150mm)', 'UltraTech Xtralite', '6-inch AAC', 'Density 550-650 kg/m3, thermal & acoustic insulation, IS 2185 Part 3.', 'Lightweight autoclaved aerated concrete blocks that reduce dead load and mortar consumption.', 'Piece', 56.00, 18.00, 100.000, 500.000, 8.00, 'assets/images/concrete_blocks.png', 1, 1),

(5, 2, 1, 'AIS-CEM-01', 'Bharathi PPC Cement (50 kg)', 'Bharathi Cement', 'PPC', 'IS 1489 Part 1 fly-ash based Pozzolana Portland Cement, low heat of hydration.', 'Smooth finish PPC cement suited for plastering, masonry, and mass concreting.', 'Bag (50 kg)', 370.00, 28.00, 20.000, 100.000, 5.50, 'assets/images/cement.png', 1, 1),
(6, 2, 2, 'AIS-SND-01', 'Double-Washed Concreting M-Sand', 'Amaravati Crushers', 'Zone II M-Sand', 'IS 383 Zone II cubical manufactured sand, silt content < 2%.', 'Eco-friendly double-washed M-Sand offering consistent grading for RCC and brick masonry.', 'Ton', 1280.00, 5.00, 5.000, 20.000, 6.00, 'assets/images/sand.png', 1, 1),
(7, 2, 12, 'AIS-WPF-01', 'Dr. Fixit Pidiproof LW+ Integral Waterproofing', 'Dr. Fixit', 'LW+ 20L', '20 Litre jerrycan, dosage 200 ml per 50 kg cement bag, reduces permeability.', 'Liquid integral waterproofing admixture for concrete, mortar and terrace slabs.', 'Can (20 L)', 2950.00, 18.00, 2.000, 10.000, 7.50, 'assets/images/waterproofing.png', 0, 1),
(8, 2, 10, 'AIS-PNT-01', 'Asian Paints Apex Ultima Exterior Emulsion', 'Asian Paints', '20L Drum', 'Weatherproof silicone-enriched exterior emulsion, 7-year performance warranty.', 'High-sheen anti-algal exterior wall paint ideal for coastal Andhra & Telangana summers.', 'Bucket (20 L)', 6450.00, 18.00, 1.000, 5.000, 6.00, 'assets/images/paints.png', 0, 1),

(9, 3, 4, 'KSH-STL-01', 'Vizag Steel Fe 500D TMT Bars (10mm / 16mm)', 'RINL Vizag Steel', 'Fe 500D', 'IS 1786 Fe 500D virgin billet TMT bars with high bendability and weldability.', 'Genuine Vizag Steel reinforcement bars with mill test certificate on every dispatch.', 'Ton', 62800.00, 18.00, 1.000, 5.000, 4.00, 'assets/images/steel.png', 1, 1),
(10, 3, 8, 'KSH-PLM-01', 'Astral CPVC Pro SDR-11 Pipes (3/4 inch x 3m)', 'Astral Pipes', 'SDR 11', 'IS 15778 hot & cold water potable plumbing pipe, 3 meter standard length.', 'Lead-free corrosion-proof CPVC plumbing pipes for residential water distribution.', 'Length (3 m)', 315.00, 18.00, 10.000, 50.000, 8.00, 'assets/images/plumbing.png', 1, 1),
(11, 3, 9, 'KSH-ELC-01', 'Polycab FR-LSH House Wire 2.5 sq.mm (90m Coil)', 'Polycab', 'FR-LSH 1100V', '99.97% pure electrolytic copper, flame retardant low smoke halogen insulation.', 'Safe internal concealed house wiring coil for lighting and power circuits.', 'Coil (90 m)', 2240.00, 18.00, 2.000, 10.000, 7.00, 'assets/images/electrical.png', 0, 1),
(12, 3, 11, 'KSH-ROF-01', 'JSW Colouron+ Galvalume Roofing Sheet (12 ft)', 'JSW Steel', '0.45mm TCT', 'AZ150 aluminium-zinc alloy coated profile sheet, 1060mm cover width.', 'Weather-resistant colour-coated roofing sheet for sheds, pergolas and industrial roofs.', 'Sheet', 1380.00, 18.00, 10.000, 40.000, 6.50, 'assets/images/roofing.png', 0, 1),

(13, 4, 3, 'PBA-BRK-01', 'First-Class Kiln Fired Red Clay Bricks', 'Palnadu Kilns', 'Class A', 'Standard 9x4.25x3 inch kiln-burnt red clay bricks, compressive strength > 5 N/mm2.', 'Uniformly burnt red clay bricks with crisp edges and low water absorption.', '1000 Nos', 7800.00, 12.00, 1.000, 5.000, 5.00, 'assets/images/bricks.png', 1, 1),
(14, 4, 3, 'PBA-BRK-02', 'Machine-Pressed Fly Ash Bricks', 'Palnadu EcoBricks', '7.5 MPa', '230x110x75 mm eco-friendly fly ash cement bricks, low breakage.', 'Precision-molded fly ash bricks requiring thinner plaster coats.', '1000 Nos', 6200.00, 12.00, 2.000, 8.000, 6.50, 'assets/images/bricks.png', 0, 1),
(15, 4, 2, 'PBA-SND-01', 'Fine River Plastering Sand (Screened)', 'Krishna Basin Sand', 'Grade-1 Fine', 'Naturally graded fine river sand screened for smooth interior & exterior wall plastering.', 'Ready-to-use screened plastering sand delivered in bulk loads.', 'Ton', 1420.00, 5.00, 4.000, 16.000, 5.00, 'assets/images/sand.png', 1, 1),
(16, 4, 5, 'PBA-AGG-01', '10mm Baby Chips Aggregate', 'Palnadu Crushers', '10mm Chips', 'Screened 10mm crushed blue metal jelly for precast slabs and paver bedding.', 'Clean 10mm aggregate suitable for interlocking pavers and thin concrete sections.', 'Ton', 1090.00, 5.00, 5.000, 20.000, 6.00, 'assets/images/aggregates.png', 0, 1),
(17, 4, 7, 'PBA-TIL-01', 'Kajaria Eternity 600x600mm Vitrified Floor Tiles', 'Kajaria', 'GVT Glossy', '4 tiles per box (1.44 sq.m / 15.5 sq.ft coverage), nano-polished stain resistant.', 'Premium double-charged vitrified flooring tiles for living rooms and bedrooms.', 'Box', 760.00, 18.00, 10.000, 60.000, 8.50, 'assets/images/tiles.png', 1, 1),

(18, 1, 13, 'DBC-RMC-01', 'Automated Batching Ready-Mix Concrete (M30 Grade)', 'Deccan RMC', 'M30 Pumpable', 'IS 456 M30 structural mix, slump 100-125mm, delivered via transit mixer.', 'Quality-tested ready-mix concrete batched with OPC 53 cement and washed M-sand.', 'Cu.m', 5450.00, 18.00, 3.000, 15.000, 5.00, 'assets/images/ready_mix.png', 1, 1),
(19, 1, 13, 'DBC-PVR-01', 'Zig-Zag Interlocking Paver Blocks (60mm M35)', 'Deccan Precast', '60mm M35', 'Vibro-compacted concrete paver blocks for driveways, walkways and parking bays.', 'High-abrasion interlocking pavers in charcoal grey and terracotta.', 'Sq.Ft', 58.00, 18.00, 100.000, 500.000, 7.00, 'assets/images/ready_mix.png', 0, 1),
(20, 1, 14, 'DBC-MCH-01', '10/7 CFT Heavy-Duty Tilting Drum Concrete Mixer', 'Greaves SitePro', '3 HP Diesel/Elec', '200L mixed batch capacity, heavy CI drum with pneumatic towing wheels.', 'Reliable site concrete mixer for slab and foundation pouring.', 'Unit', 58500.00, 18.00, 1.000, 3.000, 4.00, 'assets/images/machinery.png', 0, 1),
(21, 2, 14, 'AIS-MCH-01', 'Forward Plate Compactor (90 kg, 5.5 HP)', 'Amaravati Equip', '15 kN Centrifugal', '500x420mm heavy steel base plate for sub-base soil and paver compaction.', 'Compact walk-behind vibratory plate compactor for site preparation.', 'Unit', 34500.00, 18.00, 1.000, 2.000, 5.00, 'assets/images/machinery.png', 0, 1),
(22, 2, 15, 'AIS-WOD-01', 'Marine-Grade BWP Plywood 19mm (8x4 ft)', 'CenturyPly Sainik', 'IS 710 BWP', 'Boiling Water Proof 19mm hardwood core plywood, termite & borer resistant.', 'Architectural marine plywood for kitchen carcasses, wardrobes and shuttering.', 'Sheet (8x4 ft)', 2680.00, 18.00, 5.000, 25.000, 6.50, 'assets/images/wood_timber.png', 1, 1),
(23, 2, 15, 'AIS-WOD-02', 'Seasoned Burma Teak Door Frame Timber', 'Amaravati Timber', 'Grade-A Kiln', '5x3 inch seasoned teakwood chowkhat section, moisture content < 12%.', 'Natural seasoned teak timber for main entrance doors and architectural joinery.', 'Cu.Ft', 4250.00, 18.00, 2.000, 10.000, 5.00, 'assets/images/wood_timber.png', 0, 1),
(24, 3, 16, 'KSH-LAM-01', 'Merino 1.0mm Architectural Matte HPL Laminate', 'Merino Laminates', '1.0mm Suede', '8x4 ft high-pressure decorative laminate sheet, scratch & stain resistant.', 'Modern walnut & stone-finish decorative laminates for interiors and cabinetry.', 'Sheet (8x4 ft)', 1490.00, 18.00, 5.000, 30.000, 8.00, 'assets/images/laminates.png', 0, 1),
(25, 3, 17, 'KSH-GLS-01', '12mm Clear Toughened Architectural Glass Profile', 'Saint-Gobain', '12mm Tempered', 'IS 2553 safety tempered clear glass with anodized aluminium slim floor channel.', 'Large-format toughened glass partitions for offices, balconies and shower enclosures.', 'Sq.Ft', 265.00, 18.00, 25.000, 150.000, 6.00, 'assets/images/glass_profiles.png', 0, 1),
(26, 3, 18, 'KSH-WIN-01', 'Anthracite Grey UPVC Double-Glazed Sliding Window', 'Fenesta / Encraft', '3-Track DGU', 'Multi-chambered UV-stabilized UPVC profile with 24mm acoustic double glazing.', 'Thermal and sound-insulated sliding window system with stainless mesh track.', 'Sq.Ft', 680.00, 18.00, 20.000, 100.000, 7.50, 'assets/images/windows_blinds.png', 1, 1),
(27, 4, 18, 'PBA-BLD-01', 'Motorized Zebra & Roller Window Blinds (Set)', 'Hunter / Vista', 'Blackout Dual', 'Polyester dual-layer zebra fabric with remote-controlled tubular motor.', 'Modern light-filtering blinds for living rooms and commercial cabins.', 'Sq.Ft', 240.00, 18.00, 20.000, 100.000, 6.00, 'assets/images/windows_blinds.png', 0, 1),
(28, 3, 19, 'KSH-KIT-01', 'Nano-White Engineered Kitchen Quartz + SS304 Sink', 'Caesarstone / Carysil', '20mm Quartz', 'Non-porous stain-proof 20mm quartz countertop paired with 24x18 inch SS304 sink.', 'Complete modular kitchen counter quartz slab and sound-dampened undermount sink.', 'Sq.Ft', 485.00, 18.00, 15.000, 60.000, 7.00, 'assets/images/kitchen_quartz.png', 1, 1),
(29, 1, 20, 'DBC-ACP-01', 'Aludecor 4mm PVDF Exterior ACP Cladding Sheet', 'Aludecor', '4mm FR-B1', '8x4 ft Aluminium Composite Panel, 0.50mm skin, PVDF weather-coat finish.', 'Architectural facade cladding ACP sheet with matching mortise hardware compatibility.', 'Sheet (8x4 ft)', 3150.00, 18.00, 5.000, 25.000, 8.00, 'assets/images/acp_hardware.png', 0, 1)
ON DUPLICATE KEY UPDATE `unit_price` = VALUES(`unit_price`), `image_path` = VALUES(`image_path`);

-- ---------------------------------------------------------------------------
-- 8. Inventory & Initial Stock Transactions
-- ---------------------------------------------------------------------------
INSERT INTO `inventory`
(`inventory_id`, `product_id`, `available_qty`, `reserved_qty`, `reorder_level`, `warehouse_location`)
VALUES
(1, 1, 1250.000, 50.000, 150.000, 'Hyderabad - Jeedimetla Yard A'),
(2, 2, 48.000, 2.000, 10.000, 'Hyderabad - Steel Bay 2'),
(3, 3, 320.000, 0.000, 50.000, 'Hyderabad - Aggregate Stockpile'),
(4, 4, 4500.000, 0.000, 500.000, 'Hyderabad - Block Shed B'),
(5, 5, 980.000, 0.000, 120.000, 'Guntur - Autonagar Godown 1'),
(6, 6, 260.000, 0.000, 40.000, 'Guntur - Sand Yard'),
(7, 7, 85.000, 0.000, 15.000, 'Guntur - Chemical Rack'),
(8, 8, 60.000, 0.000, 12.000, 'Guntur - Paint Store'),
(9, 9, 55.000, 0.000, 10.000, 'Vijayawada - Steel Yard 1'),
(10, 10, 620.000, 0.000, 80.000, 'Vijayawada - Plumbing Rack'),
(11, 11, 190.000, 0.000, 30.000, 'Vijayawada - Electrical Bay'),
(12, 12, 340.000, 0.000, 50.000, 'Vijayawada - Roofing Bay'),
(13, 13, 140.000, 0.000, 20.000, 'Narasaraopet - Kiln Lot 3'),
(14, 14, 180.000, 0.000, 25.000, 'Narasaraopet - EcoYard'),
(15, 15, 210.000, 0.000, 30.000, 'Narasaraopet - Sand Dump'),
(16, 16, 18.000, 0.000, 25.000, 'Narasaraopet - Crusher Bin (Low Stock)'),
(17, 17, 420.000, 0.000, 50.000, 'Narasaraopet - Tile Showroom'),
(18, 18, 250.000, 0.000, 20.000, 'Hyderabad - Jeedimetla RMC Plant'),
(19, 19, 6000.000, 0.000, 500.000, 'Hyderabad - Precast Yard'),
(20, 20, 12.000, 0.000, 2.000, 'Hyderabad - Machinery Bay'),
(21, 21, 15.000, 0.000, 3.000, 'Guntur - Equipment Depot'),
(22, 22, 320.000, 0.000, 40.000, 'Guntur - Timber & Ply Shed'),
(23, 23, 180.000, 0.000, 20.000, 'Guntur - Seasoned Timber Yard'),
(24, 24, 450.000, 0.000, 50.000, 'Vijayawada - Laminate Gallery'),
(25, 25, 1800.000, 0.000, 200.000, 'Vijayawada - Glass Rack A'),
(26, 26, 950.000, 0.000, 100.000, 'Vijayawada - UPVC Fabrication'),
(27, 27, 800.000, 0.000, 80.000, 'Narasaraopet - Interiors Hub'),
(28, 28, 720.000, 0.000, 60.000, 'Vijayawada - Kitchen Studio'),
(29, 29, 240.000, 0.000, 30.000, 'Hyderabad - Facade & Hardware Bay')
ON DUPLICATE KEY UPDATE `available_qty` = VALUES(`available_qty`);

INSERT INTO `inventory_transactions`
(`transaction_id`, `product_id`, `transaction_type`, `quantity_change`, `available_after`, `reserved_after`, `reference_type`, `reference_id`, `notes`, `created_by_user_id`)
VALUES
(1, 1, 'initial_stock', 1300.000, 1300.000, 0.000, 'seed', 1, 'Initial opening stock for UltraTech OPC 53', 4),
(2, 1, 'reserve', -50.000, 1250.000, 50.000, 'order', 2, 'Reserved for active order ORD-2026-1002', 2),
(3, 2, 'initial_stock', 50.000, 50.000, 0.000, 'seed', 2, 'Initial opening stock for Tata Tiscon TMT', 4),
(4, 2, 'reserve', -2.000, 48.000, 2.000, 'order', 2, 'Reserved for active order ORD-2026-1002', 2)
ON DUPLICATE KEY UPDATE `notes` = VALUES(`notes`);

-- ---------------------------------------------------------------------------
-- 9. Sample RFQ & Supplier Quotations
-- ---------------------------------------------------------------------------
INSERT INTO `quotation_requests`
(`rfq_id`, `rfq_number`, `customer_id`, `title`, `site_city`, `site_area`, `site_pincode`, `site_address`, `required_delivery_date`, `notes`, `status`)
VALUES
(1, 'RFQ-2026-0001', 1, 'First Floor Slab Concrete Package - Kukatpally', 'Hyderabad', 'Kukatpally', '500072', 'Plot 42, Phase III, KPHB Colony, Hyderabad', DATE_ADD(CURDATE(), INTERVAL 5 DAY), 'Need fresh cement batch and 20mm aggregate delivered before 9 AM.', 'quoted')
ON DUPLICATE KEY UPDATE `title` = VALUES(`title`);

INSERT INTO `quotation_request_items`
(`rfq_item_id`, `rfq_id`, `category_id`, `material_name`, `preferred_brand`, `required_grade`, `unit`, `quantity`, `specifications`)
VALUES
(1, 1, 1, 'OPC 53 Grade Cement', 'UltraTech / Bharathi', 'OPC 53', 'Bag (50 kg)', 150.000, '50 kg HDPE bags, manufacture date < 15 days'),
(2, 1, 5, '20mm Crushed Aggregate', 'Any Certified Quarry', '20mm Graded', 'Ton', 25.000, 'Clean washed blue metal jelly')
ON DUPLICATE KEY UPDATE `material_name` = VALUES(`material_name`);

INSERT INTO `quotation_recipients`
(`recipient_id`, `rfq_id`, `supplier_id`, `recipient_status`)
VALUES
(1, 1, 1, 'quoted'),
(2, 1, 2, 'quoted')
ON DUPLICATE KEY UPDATE `recipient_status` = VALUES(`recipient_status`);

INSERT INTO `quotations`
(`quotation_id`, `quote_number`, `rfq_id`, `supplier_id`, `subtotal_amount`, `discount_amount`, `tax_amount`, `delivery_charge`, `total_amount`, `valid_until`, `estimated_delivery_date`, `terms_and_notes`, `status`)
VALUES
(1, 'QT-2026-0101', 1, 1, 88000.00, 5200.00, 17914.00, 0.00, 100714.00, DATE_ADD(CURDATE(), INTERVAL 10 DAY), DATE_ADD(CURDATE(), INTERVAL 4 DAY), 'Free bulk delivery to Kukatpally; UltraTech fresh factory lot.', 'submitted'),
(2, 'QT-2026-0102', 1, 2, 86500.00, 4100.00, 17560.00, 1500.00, 101460.00, DATE_ADD(CURDATE(), INTERVAL 10 DAY), DATE_ADD(CURDATE(), INTERVAL 5 DAY), 'Bharathi PPC/OPC equivalent supply from Guntur hub.', 'submitted')
ON DUPLICATE KEY UPDATE `total_amount` = VALUES(`total_amount`);

INSERT INTO `quotation_items`
(`quotation_item_id`, `quotation_id`, `rfq_item_id`, `product_id`, `item_name`, `brand`, `grade`, `unit`, `quantity`, `unit_price`, `discount_percent`, `gst_percent`, `line_total`)
VALUES
(1, 1, 1, 1, 'UltraTech OPC 53 Grade Cement', 'UltraTech', 'OPC 53', 'Bag (50 kg)', 150.000, 395.00, 6.00, 28.00, 71289.60),
(2, 1, 2, 3, '20mm Crushed Granite Blue Metal', 'Deccan Quarry', '20mm Graded', 'Ton', 25.000, 1150.00, 7.00, 5.00, 28074.38),
(3, 2, 1, 5, 'Bharathi PPC Cement (50 kg)', 'Bharathi Cement', 'PPC', 'Bag (50 kg)', 150.000, 370.00, 5.00, 28.00, 67488.00),
(4, 2, 2, NULL, '20mm Crushed Aggregate', 'Amaravati Crushers', '20mm Graded', 'Ton', 25.000, 1240.00, 4.00, 5.00, 31248.00)
ON DUPLICATE KEY UPDATE `line_total` = VALUES(`line_total`);

-- ---------------------------------------------------------------------------
-- 10. Sample Orders, Deliveries, Payments, Invoices & Reviews
-- ---------------------------------------------------------------------------
INSERT INTO `orders`
(`order_id`, `order_number`, `idempotency_key`, `customer_id`, `supplier_id`, `quotation_id`, `site_recipient_name`, `site_contact_phone`, `site_address`, `site_area`, `site_city`, `site_state`, `site_pincode`, `special_instructions`, `subtotal_amount`, `discount_amount`, `gst_amount`, `delivery_charge`, `platform_commission`, `total_amount`, `order_status`, `payment_status`, `scheduled_delivery_date`, `scheduled_time_slot`, `customer_confirmed_delivery`)
VALUES
(1, 'ORD-2026-1001', 'seed-ord-1001', 1, 1, NULL, 'Karthikeya Reddy', '9848011223', 'Plot 42, Phase III, KPHB Colony', 'Kukatpally', 'Hyderabad', 'Telangana', '500072', 'Unload near north gate.', 39500.00, 2370.00, 10396.40, 0.00, 464.13, 47526.40, 'delivered', 'paid', DATE_SUB(CURDATE(), INTERVAL 4 DAY), '09:00 AM - 12:00 PM', 1),
(2, 'ORD-2026-1002', 'seed-ord-1002', 1, 1, NULL, 'Karthikeya Reddy', '9848011223', 'Plot 42, Phase III, KPHB Colony', 'Kukatpally', 'Hyderabad', 'Telangana', '500072', 'Call site supervisor 30 mins before arrival.', 148750.00, 5805.00, 26785.10, 0.00, 1786.81, 169730.10, 'in_transit', 'paid', DATE_ADD(CURDATE(), INTERVAL 1 DAY), '06:00 AM - 09:00 AM', 0),
(3, 'ORD-2026-1003', 'seed-ord-1003', 2, 2, NULL, 'Lakshmi Narayana', '9849022334', 'D.No 5-12-88, 4th Lane, Brodipet', 'Brodipet', 'Guntur', 'Andhra Pradesh', '522002', 'Ensure dry tarpaulin cover.', 25600.00, 1536.00, 1203.20, 500.00, 481.28, 25767.20, 'delivered', 'paid', DATE_SUB(CURDATE(), INTERVAL 2 DAY), '12:00 PM - 03:00 PM', 1)
ON DUPLICATE KEY UPDATE `order_status` = VALUES(`order_status`);

INSERT INTO `order_items`
(`order_item_id`, `order_id`, `product_id`, `product_name`, `brand`, `grade`, `unit`, `quantity`, `unit_price`, `discount_percent`, `gst_percent`, `line_subtotal`, `line_discount`, `line_gst`, `line_total`)
VALUES
(1, 1, 1, 'UltraTech OPC 53 Grade Cement', 'UltraTech', 'OPC 53', 'Bag (50 kg)', 100.000, 395.00, 6.00, 28.00, 39500.00, 2370.00, 10396.40, 47526.40),
(2, 2, 1, 'UltraTech OPC 53 Grade Cement', 'UltraTech', 'OPC 53', 'Bag (50 kg)', 50.000, 395.00, 0.00, 28.00, 19750.00, 0.00, 5530.00, 25280.00),
(3, 2, 2, 'Tata Tiscon 550SD TMT Bars (12mm)', 'Tata Tiscon', 'Fe 550D', 'Ton', 2.000, 64500.00, 4.50, 18.00, 129000.00, 5805.00, 22175.10, 145370.10),
(4, 3, 6, 'Double-Washed Concreting M-Sand', 'Amaravati Crushers', 'Zone II M-Sand', 'Ton', 20.000, 1280.00, 6.00, 5.00, 25600.00, 1536.00, 1203.20, 25267.20)
ON DUPLICATE KEY UPDATE `line_total` = VALUES(`line_total`);

INSERT INTO `order_status_history`
(`history_id`, `order_id`, `status`, `remarks`, `changed_by_user_id`)
VALUES
(1, 1, 'pending', 'Order placed by customer.', 2),
(2, 1, 'confirmed', 'Confirmed by Deccan Builders Mart.', 4),
(3, 1, 'delivered', 'Delivered and confirmed at Kukatpally site.', 9),
(4, 2, 'pending', 'Order placed by customer.', 2),
(5, 2, 'confirmed', 'Stock reserved and verified.', 4),
(6, 2, 'in_transit', 'Dispatched via TS08UB4512.', 9),
(7, 3, 'delivered', 'Delivered at Guntur site.', 10)
ON DUPLICATE KEY UPDATE `remarks` = VALUES(`remarks`);

INSERT INTO `deliveries`
(`delivery_id`, `order_id`, `delivery_staff_id`, `delivery_status`, `scheduled_date`, `scheduled_time_slot`, `dispatch_notes`, `delivery_remarks`, `delivered_at`)
VALUES
(1, 1, 1, 'Delivered', DATE_SUB(CURDATE(), INTERVAL 4 DAY), '09:00 AM - 12:00 PM', '100 bags loaded dry.', 'Signed by site engineer.', DATE_SUB(NOW(), INTERVAL 4 DAY)),
(2, 2, 1, 'In Transit', DATE_ADD(CURDATE(), INTERVAL 1 DAY), '06:00 AM - 09:00 AM', 'Cement + 2T steel bar bundle.', 'En route via ORR.', NULL),
(3, 3, 2, 'Delivered', DATE_SUB(CURDATE(), INTERVAL 2 DAY), '12:00 PM - 03:00 PM', '20T M-Sand tipper.', 'Unloaded at west gate.', DATE_SUB(NOW(), INTERVAL 2 DAY))
ON DUPLICATE KEY UPDATE `delivery_status` = VALUES(`delivery_status`);

INSERT INTO `payments`
(`payment_id`, `order_id`, `customer_id`, `payment_method`, `transaction_reference`, `amount`, `payment_status`, `is_simulated`, `paid_at`)
VALUES
(1, 1, 1, 'Simulated UPI', 'UPI-SIM-88412001', 47526.40, 'completed', 1, DATE_SUB(NOW(), INTERVAL 4 DAY)),
(2, 2, 1, 'Bank Transfer Reference', 'NEFT-SIM-99023112', 169730.10, 'completed', 1, DATE_SUB(NOW(), INTERVAL 1 DAY)),
(3, 3, 2, 'Simulated UPI', 'UPI-SIM-77319044', 25767.20, 'completed', 1, DATE_SUB(NOW(), INTERVAL 2 DAY))
ON DUPLICATE KEY UPDATE `payment_status` = VALUES(`payment_status`);

INSERT INTO `invoices`
(`invoice_id`, `invoice_number`, `order_id`, `supplier_id`, `customer_id`, `subtotal_amount`, `discount_amount`, `tax_amount`, `delivery_charge`, `total_amount`, `issued_at`)
VALUES
(1, 'INV-BC-2026-1001', 1, 1, 1, 39500.00, 2370.00, 10396.40, 0.00, 47526.40, DATE_SUB(NOW(), INTERVAL 4 DAY)),
(2, 'INV-BC-2026-1002', 2, 1, 1, 148750.00, 5805.00, 26785.10, 0.00, 169730.10, DATE_SUB(NOW(), INTERVAL 1 DAY)),
(3, 'INV-BC-2026-1003', 3, 2, 2, 25600.00, 1536.00, 1203.20, 500.00, 25767.20, DATE_SUB(NOW(), INTERVAL 2 DAY))
ON DUPLICATE KEY UPDATE `invoice_number` = VALUES(`invoice_number`);

INSERT INTO `reviews`
(`review_id`, `order_id`, `customer_id`, `supplier_id`, `overall_rating`, `quality_rating`, `delivery_rating`, `comment`, `is_approved`)
VALUES
(1, 1, 1, 1, 5, 5, 5, 'Fresh UltraTech cement bags delivered right on schedule at Kukatpally.', 1),
(2, 3, 2, 2, 5, 4, 5, 'Clean washed M-Sand with accurate weighbridge slip.', 1)
ON DUPLICATE KEY UPDATE `comment` = VALUES(`comment`);

INSERT INTO `notifications`
(`notification_id`, `user_id`, `title`, `message`, `category`, `reference_type`, `reference_id`, `is_read`)
VALUES
(1, 2, 'New Quotation Received', 'Deccan Builders Mart submitted quotation QT-2026-0101 for your Kukatpally slab package.', 'quotation', 'quotation', 1, 0),
(2, 2, 'Order In Transit', 'Your order ORD-2026-1002 is currently In Transit via vehicle TS08UB4512.', 'delivery', 'order', 2, 0),
(3, 4, 'Active Order Dispatched', 'Order ORD-2026-1002 assigned to Ramesh Yadav is In Transit.', 'order', 'order', 2, 1),
(4, 1, 'Pending Supplier Verification', 'Narasaraopet Ceramics & Paints is awaiting verification review.', 'admin', 'supplier', 5, 0)
ON DUPLICATE KEY UPDATE `title` = VALUES(`title`);

INSERT INTO `messages`
(`message_id`, `sender_user_id`, `recipient_user_id`, `context_type`, `context_id`, `subject`, `body`, `is_read`)
VALUES
(1, 2, 4, 'order', 2, 'Delivery Gate Timing for ORD-2026-1002', 'Hello Srinivas garu, please ask the driver to call 30 minutes before reaching KPHB Phase 3 gate.', 1),
(2, 4, 2, 'order', 2, 'Re: Delivery Gate Timing for ORD-2026-1002', 'Sure Karthikeya, Ramesh will call you at 9848011223 before exiting ORR.', 0)
ON DUPLICATE KEY UPDATE `body` = VALUES(`body`);

INSERT INTO `complaints`
(`complaint_id`, `user_id`, `order_id`, `supplier_id`, `subject`, `description`, `status`, `admin_response`)
VALUES
(1, 3, 3, 2, 'Weighbridge slip copy needed', 'Please attach scanned weighbridge slip with the next M-Sand dispatch.', 'resolved', 'Supplier updated dispatch protocol and customer confirmed receipt.')
ON DUPLICATE KEY UPDATE `status` = VALUES(`status`);

INSERT INTO `audit_logs`
(`audit_id`, `actor_user_id`, `action`, `entity_type`, `entity_id`, `details`)
VALUES
(1, 1, 'SUPPLIER_APPROVED', 'supplier', 1, 'Approved Deccan Builders Mart (Hyderabad) after GSTIN check.'),
(2, 1, 'SUPPLIER_APPROVED', 'supplier', 2, 'Approved Amaravati Infra Supplies (Guntur).'),
(3, 1, 'SUPPLIER_APPROVED', 'supplier', 3, 'Approved Krishna Steel & Hardware Depot (Vijayawada).'),
(4, 1, 'SUPPLIER_APPROVED', 'supplier', 4, 'Approved Palnadu Bricks & Aggregates (Narasaraopet).')
ON DUPLICATE KEY UPDATE `details` = VALUES(`details`);

SET FOREIGN_KEY_CHECKS = 1;
