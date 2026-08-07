import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL("https://seventh-sense-experience.pages.dev"),
  title: "Seventh Sense — Your cognitive environment",
  description: "A calm, privacy-safe view of your multi-device cognitive environment and personalized recovery.",
  icons: { icon: "/favicon.svg", shortcut: "/favicon.svg" },
  openGraph: {
    title: "Seventh Sense",
    description: "Understand what is influencing your cognitive environment — and choose what helps.",
    images: [{ url: "/og.png", width: 1680, height: 877, alt: "Five privacy-safe signals forming one calm Seventh Sense constellation" }],
  },
  twitter: { card: "summary_large_image", images: ["/og.png"] },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
