import type { Cart, Faq, Order, Profile } from "./types";

// Phase-1 sample data. GUESS: mirrors what the orders .xlsx and FAQ documents might contain.

/** The 10 test profiles (same as backend/app/users.py). Used before /api/users answers, and in mock mode. */
export const PROFILES: Profile[] = [
  { user_id: "u01", name: "Alex", email: "alex@example.com", city: "London", address: "221B Baker Street, London", avatar: "🧑" },
  { user_id: "u02", name: "Priya Sharma", email: "priya@example.com", city: "Bengaluru", address: "14 MG Road, Bengaluru", avatar: "👩" },
  { user_id: "u03", name: "Marcus Lee", email: "marcus@example.com", city: "Toronto", address: "88 King Street West, Toronto", avatar: "👨" },
  { user_id: "u04", name: "Sofia Rossi", email: "sofia@example.com", city: "Milan", address: "Via Roma 12, Milan", avatar: "👩‍🦰" },
  { user_id: "u05", name: "Daniel Okafor", email: "daniel@example.com", city: "Lagos", address: "5 Admiralty Way, Lagos", avatar: "👨🏿" },
  { user_id: "u06", name: "Emma Johansson", email: "emma@example.com", city: "Stockholm", address: "Drottninggatan 40, Stockholm", avatar: "👱‍♀️" },
  { user_id: "u07", name: "Kenji Tanaka", email: "kenji@example.com", city: "Tokyo", address: "2-1 Dogenzaka, Shibuya, Tokyo", avatar: "🧑‍💻" },
  { user_id: "u08", name: "Olivia Brown", email: "olivia@example.com", city: "New York", address: "350 Fifth Avenue, New York", avatar: "👩‍🎤" },
  { user_id: "u09", name: "Lucas Silva", email: "lucas@example.com", city: "São Paulo", address: "Avenida Paulista 1000, São Paulo", avatar: "🧔" },
  { user_id: "u10", name: "Aisha Khan", email: "aisha@example.com", city: "Dubai", address: "12 Sheikh Zayed Road, Dubai", avatar: "👩‍🦱" },
];
export const CUSTOMER = PROFILES[0];

export const ORDERS: Order[] = [
  {
    order_id: "NV558721",
    customer_email: "alex@example.com",
    product_name: "Travel Backpack",
    product_image: "🎒",
    product_description: "30 L water-resistant backpack with a padded 16-inch laptop sleeve and a luggage strap.",
    quantity: 1,
    total: 79.99,
    currency: "USD",
    ordered_at: "2026-12-02T17:02:00Z",
    status: "out_for_delivery",
    eta: "2026-12-07T20:00:00Z",
    shipping_address: "221B Baker Street, London",
    payment_method: "Visa •••• 4242", payment_status: "paid", carrier: "UPS", tracking_number: "1Z999AA10123456784",
    timeline: [
      { status: "placed", label: "Order placed", at: "2026-12-02T17:02:00Z" },
      { status: "processing", label: "Processed", at: "2026-12-02T17:10:00Z" },
      { status: "out_for_delivery", label: "Out for delivery", at: "2026-12-06T08:17:00Z" },
      { status: "delivered", label: "Delivered", at: "2026-12-07T20:00:00Z", estimated: true },
    ],
  },
  {
    order_id: "NV553104",
    customer_email: "alex@example.com",
    product_name: "Wireless Headphones",
    product_image: "🎧",
    product_description: "Over-ear Bluetooth 5.3 headphones with active noise cancelling and 35-hour battery life.",
    quantity: 1,
    total: 129.99,
    currency: "USD",
    ordered_at: "2026-11-25T10:14:00Z",
    status: "delivered",
    eta: null,
    shipping_address: "221B Baker Street, London",
    payment_method: "Visa •••• 4242", payment_status: "paid", carrier: "FedEx", tracking_number: "771234567890",
    timeline: [
      { status: "placed", label: "Order placed", at: "2026-11-25T10:14:00Z" },
      { status: "processing", label: "Processed", at: "2026-11-25T10:32:00Z" },
      { status: "shipped", label: "Shipped", at: "2026-11-26T09:00:00Z" },
      { status: "delivered", label: "Delivered", at: "2026-11-28T15:40:00Z" },
    ],
  },
  {
    order_id: "NV549870",
    customer_email: "alex@example.com",
    product_name: "Running Sneakers",
    product_image: "👟",
    product_description: "Lightweight running shoes with a breathable mesh upper and cushioned foam sole.",
    quantity: 1,
    total: 89.99,
    currency: "USD",
    ordered_at: "2026-12-05T13:20:00Z",
    status: "processing",
    eta: "2026-12-10T20:00:00Z",
    shipping_address: "221B Baker Street, London",
    payment_method: "PayPal", payment_status: "paid", carrier: null, tracking_number: null,
    timeline: [
      { status: "placed", label: "Order placed", at: "2026-12-05T13:20:00Z" },
      { status: "processing", label: "Processed", at: "2026-12-05T14:02:00Z" },
      { status: "shipped", label: "Shipped", at: null },
      { status: "delivered", label: "Delivered", at: "2026-12-10T20:00:00Z", estimated: true },
    ],
  },
];

export const INITIAL_CART: Cart = {
  currency: "USD",
  subtotal: 0,
  items: [
    { item_id: "ci_1", product_id: "P-1021", name: "Insulated Water Bottle", image: "🧴", price: 24.5, quantity: 1 },
    { item_id: "ci_2", product_id: "P-2210", name: "Merino Wool Socks (3-pack)", image: "🧦", price: 18.0, quantity: 2 },
  ],
};

export const CATALOG = [
  { product_id: "P-3001", name: "Packing Cubes Set", image: "🧳", price: 29.0 },
  { product_id: "P-3002", name: "USB-C Power Bank", image: "🔋", price: 39.99 },
  { product_id: "P-3003", name: "Rain Cover for Backpack", image: "☔", price: 14.99 },
];

export const FAQS: Faq[] = [
  { id: "f1", category: "Orders", question: "Where is my order?", answer: "Open Orders or ask the assistant with your order ID (e.g. NV558721). You'll see each step from placed to delivered, plus the estimated delivery time.", source: "orders_faq.pdf" },
  { id: "f2", category: "Returns", question: "How do I return or exchange an item?", answer: "Items can be returned within 30 days of delivery in original condition. Start a return from the order page; a prepaid label is emailed to you.", source: "returns_policy.pdf" },
  { id: "f3", category: "Orders", question: "Can I change or cancel my order?", answer: "Orders can be changed or cancelled until they are shipped. After shipping, you can refuse delivery or start a return.", source: "orders_faq.pdf" },
  { id: "f4", category: "Payments", question: "When will I receive my refund?", answer: "Refunds are issued to the original payment method within 5–7 business days after we receive your return.", source: "payments_faq.pdf" },
  { id: "f5", category: "Shipping", question: "How do I update my shipping address?", answer: "You can update the address before the order ships from Orders → Order details. After shipping, contact support and we'll try to reroute it with the carrier.", source: "shipping_faq.pdf" },
  { id: "f6", category: "Shipping", question: "How much does shipping cost?", answer: "Standard shipping is free on orders over $50. Express (1–2 days) is $9.99.", source: "shipping_faq.pdf" },
  { id: "f7", category: "Cart", question: "Why did an item disappear from my cart?", answer: "Items are kept for 30 days. An item is removed if it goes out of stock; you'll see it under 'Saved for later' when it's back.", source: "cart_faq.pdf" },
  { id: "f8", category: "Account", question: "How do I reset my password?", answer: "Use 'Forgot password' on the sign-in page. The reset link is valid for 60 minutes.", source: "account_faq.pdf" },
];
