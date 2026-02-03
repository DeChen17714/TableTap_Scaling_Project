BEGIN;

-- Baseline test data from PRD
INSERT INTO restaurants (id, name, email, google_id, contact_email, logo_url, profile_completed)
VALUES (
    '550e8400-e29b-41d4-a716-446655440000',
    'Test Restaurant',
    'test@example.com',
    'google123',
    'test@example.com',
    'https://storage.googleapis.com/tabletap/branding/test-restaurant-logo.png',
    TRUE
)
ON CONFLICT (id) DO NOTHING;

INSERT INTO menu_items (
    id,
    restaurant_id,
    name,
    description,
    price,
    category,
    image_url,
    available
) VALUES
    (
        'bf306efc-e535-426b-81db-c1ebd4397812',
        '550e8400-e29b-41d4-a716-446655440000',
        'Burger',
        'Classic beef burger with aged cheddar and butter-toasted brioche bun.',
        12.99,
        'Main Course',
        'https://storage.googleapis.com/tabletap/menu/test-burger.jpg',
        true
    ),
    (
        '23e63e29-ac7f-466d-8c7c-176a861ec70e',
        '550e8400-e29b-41d4-a716-446655440000',
        'Pizza',
        'Margherita pizza with San Marzano tomatoes, fresh mozzarella, and basil.',
        15.99,
        'Main Course',
        'https://storage.googleapis.com/tabletap/menu/test-pizza.jpg',
        true
    ),
    (
        'e43085da-06ff-4528-847d-d43bc2568492',
        '550e8400-e29b-41d4-a716-446655440000',
        'Salad',
        'Garden salad with seasonal greens, cherry tomatoes, and herb vinaigrette.',
        8.99,
        'Appetizers',
        'https://storage.googleapis.com/tabletap/menu/test-salad.jpg',
        true
    )
ON CONFLICT (id) DO NOTHING;

INSERT INTO tables (id, restaurant_id, table_number, qr_code)
VALUES
    (
        'd8ea9ee1-0c13-4c1c-91b1-cb6ae993c5d0',
        '550e8400-e29b-41d4-a716-446655440000',
        1,
        'data:image/png;base64,TEST_RESTAURANT_TABLE_1_QR'
    ),
    (
        '91742075-a96a-4ba5-8956-f8b640b6b1f7',
        '550e8400-e29b-41d4-a716-446655440000',
        2,
        'data:image/png;base64,TEST_RESTAURANT_TABLE_2_QR'
    )
ON CONFLICT (id) DO NOTHING;

-- Demo restaurant with richer fixtures
INSERT INTO restaurants (id, name, email, google_id, contact_email, logo_url, profile_completed)
VALUES (
    '18082fa3-b792-43b5-ade9-e6dd8d62590d',
    'Demo Restaurant',
    'demo@tabletapproof.com',
    'demo-google-owner-123',
    'demo@tabletapproof.com',
    'https://storage.googleapis.com/tabletap/branding/demo-restaurant-logo.png',
    TRUE
)
ON CONFLICT (id) DO NOTHING;

INSERT INTO menu_items (
    id,
    restaurant_id,
    name,
    description,
    price,
    category,
    image_url,
    available
) VALUES
    (
        '3b38f70c-1f87-4c06-a768-312f184b7c55',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        'Charred Shishito Peppers',
        'Blistered peppers with smoky sea salt and yuzu aioli.',
        9.50,
        'Appetizers',
        'https://storage.googleapis.com/tabletap/menu/charred-shishito-peppers.jpg',
        true
    ),
    (
        '678116f1-c56f-4992-ae1b-d4b51374ddd1',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        'Seared Scallops',
        'Pan-seared scallops with cauliflower purée and crispy pancetta.',
        14.25,
        'Appetizers',
        'https://storage.googleapis.com/tabletap/menu/seared-scallops.jpg',
        true
    ),
    (
        '264091f5-65ca-4a21-87fe-b03ebb64c9f5',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        'Smoked Brisket Tacos',
        'Mesquite-smoked brisket with pickled onions and jalapeño crema.',
        17.50,
        'Main Course',
        'https://storage.googleapis.com/tabletap/menu/smoked-brisket-tacos.jpg',
        true
    ),
    (
        'c2474f24-09a4-4cb6-bce3-9cdfe9ddf8b6',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        'Citrus Glazed Salmon',
        'Sustainably sourced salmon with blood orange glaze and charred broccolini.',
        22.00,
        'Main Course',
        'https://storage.googleapis.com/tabletap/menu/citrus-glazed-salmon.jpg',
        true
    ),
    (
        '855c48c4-08df-47f5-bd4f-796862a339ee',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        'Black Garlic Ramen',
        'Slow-simmered tare, chashu pork belly, and soft-boiled egg.',
        15.75,
        'Main Course',
        'https://storage.googleapis.com/tabletap/menu/black-garlic-ramen.jpg',
        true
    ),
    (
        '5906b319-bfbe-4e08-8b77-eb208523f6ee',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        'Salted Caramel Cheesecake',
        'Baked cheesecake with burnt caramel drizzle and almond praline.',
        9.25,
        'Desserts',
        'https://storage.googleapis.com/tabletap/menu/salted-caramel-cheesecake.jpg',
        true
    ),
    (
        '929de0d6-5f53-42ce-8304-bf98aa367d97',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        'Dark Chocolate Mousse',
        'Belgian dark chocolate mousse with cocoa nib crunch.',
        8.50,
        'Desserts',
        'https://storage.googleapis.com/tabletap/menu/dark-chocolate-mousse.jpg',
        true
    ),
    (
        '57ef89de-8525-461c-885d-feaeb1410335',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        'Cold Brew Tonic',
        'Single-origin cold brew with tonic water and grapefruit zest.',
        5.75,
        'Beverages',
        'https://storage.googleapis.com/tabletap/menu/cold-brew-tonic.jpg',
        true
    ),
    (
        'd8701bf1-eb8e-44fe-8242-073cdfd817b4',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        'Sparkling Yuzu Iced Tea',
        'Sparkling jasmine tea infused with yuzu and mint.',
        4.95,
        'Beverages',
        'https://storage.googleapis.com/tabletap/menu/sparkling-yuzu-iced-tea.jpg',
        true
    ),
    (
        '8a12e2b8-a0d5-4846-bac5-8dafa1fb2c11',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        'Truffle Parmesan Fries',
        'Hand-cut fries tossed in truffle oil, parmesan, and rosemary.',
        7.95,
        'Sides',
        'https://storage.googleapis.com/tabletap/menu/truffle-parmesan-fries.jpg',
        true
    )
ON CONFLICT (id) DO NOTHING;

INSERT INTO tables (id, restaurant_id, table_number, qr_code)
VALUES
    (
        '64dc492d-72b2-4585-8574-17202872c8fd',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        1,
        'data:image/png;base64,DEMO_TABLE_1_QR'
    ),
    (
        '509cd3a0-d799-4068-beb4-a7dd7b3a1b36',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        2,
        'data:image/png;base64,DEMO_TABLE_2_QR'
    ),
    (
        'e96bd4e3-9faa-4c80-a425-3d5d810043f0',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        3,
        'data:image/png;base64,DEMO_TABLE_3_QR'
    ),
    (
        '2408f858-cc7e-4ccd-b8a3-bafe0127fd09',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        4,
        'data:image/png;base64,DEMO_TABLE_4_QR'
    ),
    (
        'c75bf677-221c-4f43-b981-a31c716a7cf2',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        5,
        'data:image/png;base64,DEMO_TABLE_5_QR'
    ),
    (
        '4053f179-188e-41b8-9424-fd2c60ec0e48',
        '18082fa3-b792-43b5-ade9-e6dd8d62590d',
        6,
        'data:image/png;base64,DEMO_TABLE_6_QR'
    )
ON CONFLICT (id) DO NOTHING;

INSERT INTO orders (
    id,
    restaurant_id,
    table_id,
    order_number,
    status,
    total
) VALUES (
    '59e867fa-34f9-4a4c-8bfd-549c7f0561ec',
    '18082fa3-b792-43b5-ade9-e6dd8d62590d',
    '64dc492d-72b2-4585-8574-17202872c8fd',
    1001,
    'pending',
    50.75
)
ON CONFLICT (id) DO NOTHING;

INSERT INTO order_items (
    id,
    order_id,
    menu_item_id,
    quantity,
    price,
    notes
) VALUES
    (
        '484d8bc3-d24a-4e80-a660-ee9fc4e208d6',
        '59e867fa-34f9-4a4c-8bfd-549c7f0561ec',
        '264091f5-65ca-4a21-87fe-b03ebb64c9f5',
        2,
        17.50,
        'Extra lime wedges'
    ),
    (
        '8600cf69-14ff-4e97-af23-22af797a5d3a',
        '59e867fa-34f9-4a4c-8bfd-549c7f0561ec',
        '855c48c4-08df-47f5-bd4f-796862a339ee',
        1,
        15.75,
        'Add soft-boiled egg'
    )
ON CONFLICT (id) DO NOTHING;

COMMIT;
