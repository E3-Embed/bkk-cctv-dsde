import type { Metadata, Viewport } from "next";
import {
  Anuphan,
  Inter,
  JetBrains_Mono,
  Newsreader,
  Trirong,
} from "next/font/google";
import "./globals.css";
import { AppShell } from "@/components/AppShell";
import { LanguageProvider } from "@/lib/i18n";
import { ThemeProvider } from "@/lib/theme-mode";

const anuphan = Anuphan({
  variable: "--font-anuphan",
  subsets: ["thai", "latin"],
  weight: ["300", "400", "500", "600", "700"],
  display: "swap",
});

const jetbrains = JetBrains_Mono({
  variable: "--font-jetbrains",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  display: "swap",
});

/* Latin UI — copied from Resend / Linear (Inter) */
const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
  display: "swap",
});

/* Latin display serif — Resend's Domaine-family direction (free stand-in) */
const newsreader = Newsreader({
  variable: "--font-newsreader",
  subsets: ["latin"],
  style: ["normal"],
  display: "swap",
});

/* Thai display serif to pair with Newsreader */
const trirong = Trirong({
  variable: "--font-trirong",
  subsets: ["thai", "latin"],
  weight: ["300", "400", "500", "600"],
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "BKK CCTV · Traffic observatory",
    template: "%s · BKK CCTV",
  },
  description:
    "Dashboard วิเคราะห์การจราจรจากกล้อง CCTV กทม. 99 จุด ระหว่าง 25–31 สิงหาคม 2026",
  openGraph: {
    title: "BKK CCTV · Traffic observatory",
    description:
      "99 BMA CCTV cameras · 60,204 counted frames · 25–31 August 2026 · 06:00–21:00 ICT",
    type: "website",
    locale: "th_TH",
  },
};

export const viewport: Viewport = {
  themeColor: "#08090a",
};

const themeScript = `(function(){try{var t=localStorage.getItem("bkk-theme");if(t!=="daylight"&&t!=="obsidian")t="obsidian";document.documentElement.dataset.theme=t;var s=localStorage.getItem("bkk-sidebar");if(s!=="collapsed")s="expanded";document.documentElement.dataset.sidebar=s;}catch(e){}})();`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="th"
      data-theme="obsidian"
      data-scroll-behavior="smooth"
      suppressHydrationWarning
      className={`${anuphan.variable} ${jetbrains.variable} ${inter.variable} ${newsreader.variable} ${trirong.variable} h-full`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-full antialiased">
        <LanguageProvider>
          <ThemeProvider>
            <AppShell>{children}</AppShell>
          </ThemeProvider>
        </LanguageProvider>
      </body>
    </html>
  );
}
