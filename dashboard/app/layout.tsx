import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'DevSight Dashboard',
  description: 'AI-powered code review and security audit',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}
