import type { Metadata } from "next";
import { Space_Grotesk, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  variable: "--font-space-grotesk",
  weight: ["400", "500", "600", "700"],
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
  weight: ["400", "500", "600", "700"],
});

export const metadata: Metadata = {
  title: "FILIGREE · Decentralized Anti-AI Forgery & C2PA Provenance Subnet",
  description:
    "Bittensor v11 50/50 Red-Blue adversarial watermarking subnet with Rust deterministic verification, pixel-level tamper heatmaps, and Subtensor EVM C2PA soft-binding.",
  icons: {
    icon: "/brand/filigree-logo.png",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`dark ${spaceGrotesk.variable} ${jetbrainsMono.variable}`}>
      <body className="min-h-screen bg-[#090B10] font-sans text-[#E8EEF9] antialiased selection:bg-[#00E5FF]/25 selection:text-[#00E5FF]">
        {children}
      </body>
    </html>
  );
}
