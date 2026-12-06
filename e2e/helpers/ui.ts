import { expect, type Locator, type Page } from "@playwright/test";

/** The chat panel on the home page (or the "Ask Nova" drawer on other pages). */
export const chatPanel = (page: Page): Locator =>
  page.getByRole("region", { name: "Chat with Nova" }).or(page.getByRole("dialog", { name: "Chat with Nova" })).first();

/** Type a message, send it and wait for the agents' reply. Returns the last assistant message block. */
export async function askNova(page: Page, text: string): Promise<Locator> {
  const panel = chatPanel(page);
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
