import Link from 'next/link';
import { RuntimeConsole } from '@/components/features/RuntimeConsole';

export function Layout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b bg-background">
        <div className="container mx-auto px-4 h-16 flex items-center justify-between">
          <Link href="/" className="font-bold text-xl">
            NovelForge AI
          </Link>
          <nav className="flex gap-4">
            <Link href="/" className="text-sm font-medium hover:underline">
              工作台
            </Link>
            <Link href="/novels/create" className="text-sm font-medium hover:underline">
              创建小说
            </Link>
          </nav>
        </div>
      </header>
      <main className="flex-1 container mx-auto px-4 py-8">
        {children}
      </main>
      <footer className="border-t py-6 text-center text-sm text-muted-foreground">
        © 2024 NovelForge AI. All rights reserved.
      </footer>
      <RuntimeConsole />
    </div>
  );
}
