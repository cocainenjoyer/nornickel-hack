import { type ReactNode } from "react"
import { FlaskConical, UploadCloud, Settings } from "lucide-react"
import { ThemeToggle } from "./theme-toggle"
import { Button } from "./ui/button"

interface LayoutProps {
  children: ReactNode
  currentView: "generate" | "upload"
  onViewChange: (view: "generate" | "upload") => void
}

export function Layout({ children, currentView, onViewChange }: LayoutProps) {
  return (
    <div className="flex h-screen w-full bg-background overflow-hidden">
      {/* Sidebar */}
      <aside className="w-16 md:w-64 border-r border-border bg-card/50 flex flex-col justify-between backdrop-blur-sm z-10 transition-all">
        <div className="p-4 flex flex-col gap-4">
          <div className="flex items-center gap-3 px-2 py-4 mb-4">
            <div className="w-8 h-8 rounded-md bg-primary flex items-center justify-center shrink-0">
              <FlaskConical className="w-5 h-5 text-primary-foreground" />
            </div>
            <span className="font-semibold text-lg hidden md:block">Фабрика Гипотез</span>
          </div>

          <nav className="flex flex-col gap-2">
            <Button
              variant={currentView === "generate" ? "secondary" : "ghost"}
              className="justify-start gap-3 h-11"
              onClick={() => onViewChange("generate")}
            >
              <FlaskConical className="w-5 h-5 shrink-0" />
              <span className="hidden md:block">Генерация</span>
            </Button>
            <Button
              variant={currentView === "upload" ? "secondary" : "ghost"}
              className="justify-start gap-3 h-11"
              onClick={() => onViewChange("upload")}
            >
              <UploadCloud className="w-5 h-5 shrink-0" />
              <span className="hidden md:block">База знаний</span>
            </Button>
          </nav>
        </div>

        <div className="p-4 flex flex-col gap-4">
          <ThemeToggle />
          <Button variant="ghost" className="justify-start gap-3 h-11 text-muted-foreground">
            <Settings className="w-5 h-5 shrink-0" />
            <span className="hidden md:block">Настройки</span>
          </Button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col relative z-0">
        {children}
      </main>
    </div>
  )
}
