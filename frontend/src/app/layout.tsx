import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'Wealth & Market Intelligence Suite',
  description: 'AI-powered financial intelligence platform providing deep dive analysis of companies through SEC filings, sentiment analysis, and technical indicators.',
  viewport: 'width=device-width, initial-scale=1',
  themeColor: '#ffffff',
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="en">
      <body className="antialiased min-h-screen bg-gray-50">
        {/* Skip to main content link for keyboard users */}
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>
        
        <header className="bg-white shadow-sm border-b border-gray-200">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
            <h1 className="text-2xl font-bold text-gray-900">
              Wealth & Market Intelligence Suite
            </h1>
          </div>
        </header>
        <main id="main-content" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          {children}
        </main>
        <footer className="bg-white border-t border-gray-200 mt-auto">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
            <p className="text-sm text-gray-600 text-center">
              © 2026 Wealth & Market Intelligence Suite. All rights reserved.
            </p>
          </div>
        </footer>
      </body>
    </html>
  )
}
