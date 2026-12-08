import type { Metadata } from "next";
import Script from "next/script";
import { Geist, Geist_Mono, Sora } from "next/font/google";
import "./globals.css";
import { Providers } from "@/components/providers";
import { AppShell } from "@/components/app-shell";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });
const sora = Sora({ variable: "--font-sora", subsets: ["latin"], weight: ["500", "600", "700", "800"] });

export const metadata: Metadata = {
  title: "NovaShop Support Assistant",
  description: "AI customer support for orders, cart, FAQs and escalation.",
};

// Autofill / password-manager extensions stamp attributes like fdprocessedid on buttons and inputs
// before React hydrates, which React reports as a hydration mismatch. Strip them as they appear
// until the page has settled; after hydration they no longer matter.
const EXTENSION_ATTRS = ["fdprocessedid", "data-lastpass-icon-root", "data-com-onepassword-filled"];
const stripExtensionAttrs = `(() => {
  const names = ${JSON.stringify(EXTENSION_ATTRS)};
  const sel = names.map((n) => "[" + n + "]").join(",");
  const strip = (root) => {
    if (!root || !root.querySelectorAll) return;
    if (root.matches && root.matches(sel)) names.forEach((n) => root.removeAttribute(n));
    root.querySelectorAll(sel).forEach((el) => names.forEach((n) => el.removeAttribute(n)));
  };
  strip(document.documentElement);
  const obs = new MutationObserver((list) => {
    for (const m of list) {
      if (m.type === "attributes") m.target.removeAttribute(m.attributeName);
      else m.addedNodes.forEach(strip);
    }
  });
  obs.observe(document.documentElement, { subtree: true, childList: true, attributes: true, attributeFilter: names });
  addEventListener("load", () => setTimeout(() => obs.disconnect(), 3000));
})();`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={`${geistSans.variable} ${geistMono.variable} ${sora.variable} h-full antialiased`}>
      <body className="min-h-full font-sans" suppressHydrationWarning>
        {/* beforeInteractive: Next puts it in <head> and runs it before React hydrates */}
        <Script id="strip-extension-attrs" strategy="beforeInteractive">{stripExtensionAttrs}</Script>
        <Providers>
          <AppShell>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}
