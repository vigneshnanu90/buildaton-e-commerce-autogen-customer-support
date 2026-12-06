import { expect, test } from "@playwright/test";
import { readSheet, resetData } from "../../helpers/data";
import { tc } from "../../helpers/tc";
import { askNova, cartLink, chatPanel } from "../../helpers/ui";

test.beforeEach(async ({ page }) => {
  resetData();
  await page.goto("/");
});

const trace = (page: import("@playwright/test").Page) => page.getByText("Behind the reply").locator("..");

tc("UI-HOME-01", "Home page loads with chat, quick actions, live order and FAQs from the backend", {
  type: "positive", req: ["REQ-UI"],
  expected: "Heading, chat greeting, quick actions, 'Behind the reply' panel, 'Your order' NV549870 and the cart badge (3) from the API",
}, async ({ page }) => {
  await expect(page.getByRole("heading", { name: /Your AI support assistant/ })).toBeVisible();
  await expect(chatPanel(page)).toContainText("I'm Nova");
  await expect(page.getByText("Quick actions")).toBeVisible();
  await expect(trace(page)).toContainText("Managing Agent");
  await expect(page.getByText("#NV549870")).toBeVisible();
  await expect(cartLink(page)).toContainText("3");
});

tc("UI-CHAT-01", "Order question shows the agent's answer, an order card and the Order Agent route", {
  type: "positive", req: ["REQ-UI", "REQ-MANAGE", "REQ-ORDERS"],
  expected: "Order card #NV558721 with 'Out for delivery', 'Payment paid' and UPS tracking; trace highlights Order Agent + Orders (.xlsx)",
}, async ({ page }) => {
  const reply = await askNova(page, "Where is order NV558721?");
  await expect(reply).toContainText("Order Agent");
  await expect(reply.getByText("Order #NV558721")).toBeVisible();
  await expect(reply).toContainText("Out for delivery");
  await expect(reply).toContainText("Payment paid");
  await expect(reply).toContainText("UPS · 1Z999AA10123456784");
  await expect(trace(page).getByText("Order Agent", { exact: true })).toHaveClass(/font-medium/);
  await expect(trace(page).getByText("Orders (.xlsx)", { exact: true })).toHaveClass(/font-medium/);
});

tc("UI-CHAT-02", "Add to cart from chat: cart card, badge and /cart page update; row appended to cart.xlsx", {
  type: "positive", req: ["REQ-UI", "REQ-CART"],
  expected: "Cart card lists Bluetooth Speaker; badge 3 -> 4; /cart shows it; cart.xlsx last row is P-1005",
}, async ({ page }) => {
  const reply = await askNova(page, "Add a bluetooth speaker to my cart");
  await expect(reply).toContainText("Bluetooth Speaker");
  await expect(cartLink(page)).toContainText("4");
  expect((await readSheet("cart.xlsx", "cart")).at(-1)?.product_id).toBe("P-1005");
  await cartLink(page).click();
  await expect(page.getByText("Bluetooth Speaker").first()).toBeVisible();
});

tc("UI-CHAT-03", "FAQ question shows the knowledge-base card and the RAG step", {
  type: "positive", req: ["REQ-UI", "REQ-FAQ"],
  expected: "'Retrieved from the knowledge base' card with a match %, and 'Retrieved from vector store' in Behind the reply",
}, async ({ page }) => {
  const reply = await askNova(page, "Can I bring your power bank on my flight?");
  await expect(reply).toContainText("Support Agent");
  await expect(reply).toContainText("Retrieved from the knowledge base");
  await expect(reply).toContainText(/\d+% match/);
  await expect(trace(page)).toContainText("Retrieved from vector store");
});

tc("UI-CHAT-04", "New question: 'added to the knowledge base' card, then visible in the Help center", {
  type: "positive", req: ["REQ-UI", "REQ-FAQ"],
  expected: "'New answer added to the FAQ knowledge base' card; trace says 'New Q&A embedded'; /faqs lists it with 'Learned from chat'",
}, async ({ page }) => {
  const reply = await askNova(page, "How do I clean white leather sneakers?");
  await expect(reply).toContainText("New answer added to the FAQ knowledge base");
  await expect(trace(page)).toContainText("New Q&A embedded into the vector store");
  await reply.getByRole("link", { name: "View in Help center" }).click();
  await expect(page).toHaveURL(/\/faqs\?open=learned-/);
  await expect(page.getByText("Learned from chat").first()).toBeVisible();
  await expect(page.getByText(/1\s*learned from chat/)).toBeVisible();
});

tc("UI-CHAT-05", "Ask for a human, fill the form in the chat and send it", {
  type: "positive", req: ["REQ-UI", "REQ-GMAIL"],
  expected: "Escalation form appears under the reply; after Send it becomes 'Form sent: ticket created' with the subject, and escalations.xlsx has the ticket",
}, async ({ page }) => {
  const reply = await askNova(page, "I want to talk to a human");
  await expect(reply.getByRole("button", { name: "Send to support" })).toBeVisible();
  await reply.getByLabel("Subject").fill("Need help with my order");
  await reply.getByLabel("Message").fill("My parcel is late, please check.");
  await reply.getByRole("button", { name: "Send to support" }).click();
  await expect(reply.getByText("Form sent: ticket created")).toBeVisible();
  await expect(reply.getByText("Need help with my order")).toBeVisible();
  await expect(reply.getByText(/email notification couldn.t be sent/)).toBeVisible(); // Gmail is off in the e2e run
  const ticketId = await reply.locator("span.font-mono").first().innerText();
  const rows = await readSheet("escalations.xlsx", "tickets");
  expect(rows.map((r) => r.ticket_id)).toContain(ticketId);
});

tc("UI-CHAT-06", "Empty or whitespace-only message can't be sent", {
  type: "negative", req: ["REQ-UI"],
  expected: "Send button disabled for '' and '   '; no request is made",
}, async ({ page }) => {
  const panel = chatPanel(page);
  let calls = 0;
  page.on("request", (r) => { if (r.url().includes("/api/chat")) calls++; });
  await expect(panel.getByRole("button", { name: "Send" })).toBeDisabled();
  await panel.locator("#chat-input").fill("   ");
  await expect(panel.getByRole("button", { name: "Send" })).toBeDisabled();
  await panel.locator("#chat-input").press("Enter");
  expect(calls).toBe(0);
});

tc("UI-CHAT-07", "Backend error is shown to the user and the chat stays usable", {
  type: "negative", req: ["REQ-UI", "REQ-API"],
  expected: "A 500 from /api/chat shows the API's detail message in an alert; the next message works",
}, async ({ page }) => {
  await page.route("**/api/chat", (route) => route.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ detail: "Agents are unavailable" }) }));
  const panel = chatPanel(page);
  await panel.locator("#chat-input").fill("Where is order NV558721?");
  await panel.getByRole("button", { name: "Send" }).click();
  await expect(panel.getByRole("alert")).toContainText("Agents are unavailable");
  await page.unroute("**/api/chat");
  const reply = await askNova(page, "Hi!");
  await expect(reply).toContainText("Managing Agent");
});

tc("UI-CHAT-08", "Long message is accepted and the layout doesn't break", {
  type: "edge", req: ["REQ-UI"],
  expected: "A ~1500-character message is sent and answered; the input clears",
}, async ({ page }) => {
  const long = "I have a question about returns. " + "Please be detailed. ".repeat(75);
  const reply = await askNova(page, long.trim());
  await expect(reply).toBeVisible();
  await expect(chatPanel(page).locator("#chat-input")).toHaveValue("");
});

tc("UI-CHAT-09", "Suggestion chips send a message", {
  type: "positive", req: ["REQ-UI", "REQ-CART"],
  expected: "Clicking 'Show my cart' under the greeting answers with the cart card",
}, async ({ page }) => {
  const panel = chatPanel(page);
  await panel.getByRole("button", { name: "Show my cart" }).click();
  await expect(panel.getByLabel("Nova is typing")).toBeHidden({ timeout: 120_000 });
  await expect(panel).toContainText("Insulated Water Bottle");
  await expect(panel.getByRole("link", { name: "Open cart" })).toBeVisible();
});

tc("UI-CHAT-10", "Delete an order from chat removes it from the Orders page", {
  type: "positive", req: ["REQ-UI", "REQ-ORDERS"],
  expected: "After 'delete order NV512985 from my history', /orders lists 15 orders and not NV512985",
}, async ({ page }) => {
  await askNova(page, "Please delete order NV512985 from my order history");
  await page.goto("/orders");
  const rows = page.locator("main ul > li");
  await expect(rows).toHaveCount(15);
  await expect(rows.first()).toContainText("#NV549870");
  await expect(rows.filter({ hasText: "#NV512985" })).toHaveCount(0);
});
