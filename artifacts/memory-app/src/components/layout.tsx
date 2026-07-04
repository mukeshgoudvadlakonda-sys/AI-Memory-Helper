import { useAuth } from "@/hooks/use-auth";
import { Link, useLocation } from "wouter";
import { useTheme } from "next-themes";
import { Button } from "@/components/ui/button";
import { BookOpen, Home, Library, LogOut, Moon, Plus, Sun } from "lucide-react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout, isLoading } = useAuth();
  const [, setLocation] = useLocation();
  const { theme, setTheme } = useTheme();
  const [location] = useLocation();

  const handleLogout = async () => {
    await logout();
    setLocation("/login");
  };

  const navItems = [
    { href: "/", label: "Dashboard", icon: Home },
    { href: "/memories", label: "All Memories", icon: Library },
  ];

  return (
    <div className="flex min-h-[100dvh] w-full bg-background selection:bg-primary/20">
      <aside className="hidden w-64 flex-col border-r bg-card/50 backdrop-blur-sm md:flex">
        <div className="p-6 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-sm">
            <BookOpen className="h-5 w-5" />
          </div>
          <div>
            <h1 className="font-serif font-semibold tracking-tight">Memory Vault</h1>
          </div>
        </div>

        <ScrollArea className="flex-1 px-4">
          <div className="space-y-1 py-2">
            {navItems.map((item) => {
              const isActive = location === item.href || (item.href !== "/" && location.startsWith(item.href));
              return (
                <Link key={item.href} href={item.href}>
                  <div
                    className={`flex cursor-pointer items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors hover:bg-secondary/60 ${
                      isActive ? "bg-secondary text-secondary-foreground font-medium" : "text-muted-foreground"
                    }`}
                  >
                    <item.icon className="h-4 w-4" />
                    {item.label}
                  </div>
                </Link>
              );
            })}
          </div>

          <div className="mt-8 px-3">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground/60">Actions</h3>
            <Link href="/memories/new">
              <Button variant="outline" className="w-full justify-start gap-2 shadow-sm bg-background border-dashed">
                <Plus className="h-4 w-4" />
                New Memory
              </Button>
            </Link>
          </div>
        </ScrollArea>

        <div className="p-4 mt-auto">
          <Separator className="mb-4" />
          <div className="flex items-center justify-between px-2">
            <div className="flex flex-col truncate">
              {isLoading ? (
                <>
                  <Skeleton className="h-4 w-24 mb-1" />
                  <Skeleton className="h-3 w-32" />
                </>
              ) : (
                <>
                  <span className="text-sm font-medium truncate">{user?.email}</span>
                  <span className="text-xs text-muted-foreground">Personal Vault</span>
                </>
              )}
            </div>
            <div className="flex items-center gap-1">
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8 rounded-full"
                onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
                title="Toggle theme"
              >
                <Sun className="h-4 w-4 rotate-0 scale-100 transition-all dark:-rotate-90 dark:scale-0" />
                <Moon className="absolute h-4 w-4 rotate-90 scale-0 transition-all dark:rotate-0 dark:scale-100" />
                <span className="sr-only">Toggle theme</span>
              </Button>
              <Button variant="ghost" size="icon" className="h-8 w-8 rounded-full text-muted-foreground hover:text-destructive" onClick={handleLogout} title="Sign out">
                <LogOut className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </div>
      </aside>

      <main className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Mobile Header */}
        <header className="flex h-14 items-center justify-between border-b bg-card/50 px-4 backdrop-blur-sm md:hidden">
          <div className="flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-primary" />
            <span className="font-serif font-semibold">Memory Vault</span>
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8 rounded-full"
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            >
              <Sun className="h-4 w-4 rotate-0 scale-100 transition-all dark:-rotate-90 dark:scale-0" />
              <Moon className="absolute h-4 w-4 rotate-90 scale-0 transition-all dark:rotate-0 dark:scale-100" />
            </Button>
            <Link href="/memories/new">
              <Button size="icon" variant="ghost" className="h-8 w-8 rounded-full">
                <Plus className="h-5 w-5" />
              </Button>
            </Link>
          </div>
        </header>

        <div className="flex-1 overflow-auto">
          <div className="mx-auto max-w-5xl p-4 md:p-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
            {children}
          </div>
        </div>
      </main>
    </div>
  );
}
