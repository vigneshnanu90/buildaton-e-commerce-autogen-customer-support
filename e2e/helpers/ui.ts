import { expect, type Locator, type Page } from "@playwright/test";

/** The chat panel inside the "Ask Nova" drawer (docked on the right on desktop). */
export const chatPanel = (page: Page): Locator =>
  page.getByRole("region", { name: "Chat with Nova" }).or(page.getByRole("dialog", { name: "Chat with Nova" })).first();

/** The chat starts closed behind the "Ask Nova" launcher; open it if needed and return the panel. */
export async function openChat(page: Page): Promise<Locator> {
  const dialog = page.getByRole("dialog", { name: "Chat with Nova" });
  if (!(await dialog.isVisible())) await page.getByLabel("Ask Nova", { exact: true }).click();
  await expect(dialog).toBeVisible();
  return chatPanel(page);
}

/** The home page's Live Route diagram: one node per agent / data store, `data-on` when the last reply used it. */
export const flowNode = (page: Page, id: "you" | "gate" | "router" | "order" | "support" | "orders" | "cart" | "faq" | "gmail") =>
  page.getByTestId(`flow-${id}`);

/** Type a message, send it and wait for the agents' reply. Returns the last assistant message block. */
export async function askNova(page: Page, text: string): Promise<Locator> {
  const panel = await openChat(page);
  await panel.locator("#chat-input").fill(text);
  await panel.getByRole("button", { name: "Send" }).click();
  const typing = panel.getByLabel("Nova is typing");
  await expect(typing).toBeVisible();
  await expect(typing).toBeHidden({ timeout: 120_000 });
  await expect(panel.getByRole("alert")).toHaveCount(0);
  // assistant messages are the blocks with an agent badge; the last one is the reply
  return panel.locator("div.rise").filter({ has: page.locator("p.rounded-tl-md") }).last();
}

export const cartLink = (page: Page) => page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: /Cart/ });
