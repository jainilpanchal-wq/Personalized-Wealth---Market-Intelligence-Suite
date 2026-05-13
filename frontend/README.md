# Wealth & Market Intelligence Suite - Frontend

Next.js 14+ frontend dashboard for the Personalized Wealth & Market Intelligence Suite.

## Features

- **Real-time Analysis**: Server-Sent Events (SSE) streaming for live progress updates
- **Interactive Charts**: Technical analysis visualization with Recharts
- **Responsive Design**: Mobile-first design (375px to 1920px)
- **Accessibility**: WCAG 2.1 Level AA compliant
- **State Management**: Zustand for efficient client state
- **Type Safety**: Full TypeScript coverage

## Tech Stack

- **Framework**: Next.js 14+ (App Router)
- **Language**: TypeScript
- **Styling**: Tailwind CSS
- **Charts**: Recharts
- **State**: Zustand
- **HTTP**: Native Fetch API with EventSource for SSE

## Getting Started

### Prerequisites

- Node.js 18+ and npm

### Installation

```bash
# Install dependencies
npm install

# Copy environment variables
cp .env.example .env.local

# Update NEXT_PUBLIC_API_URL in .env.local to point to your FastAPI backend
```

### Development

```bash
# Start development server
npm run dev

# Open http://localhost:3000
```

### Build

```bash
# Create production build
npm run build

# Start production server
npm start
```

### Type Checking

```bash
# Run TypeScript compiler check
npm run type-check
```

### Linting

```bash
# Run ESLint
npm run lint
```

## Project Structure

```
frontend/
├── src/
│   ├── app/                    # Next.js App Router pages
│   │   ├── layout.tsx          # Root layout
│   │   ├── page.tsx            # Home page (search)
│   │   ├── analysis/           # Analysis results pages
│   │   └── globals.css         # Global styles
│   ├── components/             # React components
│   │   ├── search/             # Search page components
│   │   ├── analysis/           # Analysis dashboard components
│   │   └── ui/                 # Reusable UI components
│   ├── hooks/                  # Custom React hooks
│   ├── store/                  # Zustand stores
│   └── lib/                    # Utility functions
├── public/                     # Static assets
└── package.json
```

## Environment Variables

- `NEXT_PUBLIC_API_URL`: FastAPI backend URL (default: http://localhost:8000)

## Components

### Search Page
- Company ticker input with validation
- Real-time validation feedback
- Keyboard accessible

### Analysis Dashboard
- **Progress Tracker**: Real-time agent status updates
- **Summary Card**: AI-generated investment summary
- **Chart Panel**: Interactive price and indicator charts
- **MACD Panel**: MACD indicator visualization
- **RSI Panel**: RSI indicator with overbought/oversold zones
- **Sentiment Panel**: Market sentiment gauge and trending topics
- **Risk Panel**: SEC filing risk factors
- **Citation Panel**: Source transparency and traceability

## Accessibility

All components follow WCAG 2.1 Level AA guidelines:
- Semantic HTML
- ARIA labels and roles
- Keyboard navigation
- Focus management
- Color contrast (minimum 4.5:1)
- Screen reader support

## Performance

- Server-side rendering for initial page load
- Client-side navigation with React
- Optimized bundle splitting
- Image optimization
- CSS purging in production

## Browser Support

- Chrome/Edge (latest 2 versions)
- Firefox (latest 2 versions)
- Safari (latest 2 versions)
- Mobile browsers (iOS Safari, Chrome Android)

## License

Part of the Personalized Wealth & Market Intelligence Suite.
