import { type ReactNode } from "react"
import { FlaskConical, UploadCloud, Settings, Database, Info, Wand2 } from "lucide-react"
import { ThemeToggle } from "./theme-toggle"
import { Button } from "./ui/button"

interface LayoutProps {
  children: ReactNode
  currentView: "generate" | "upload" | "about"
  onViewChange: (view: "generate" | "upload" | "about") => void
  isDemoMode: boolean
  setIsDemoMode: (val: boolean) => void
}

export function Layout({ children, currentView, onViewChange, isDemoMode, setIsDemoMode }: LayoutProps) {
  return (
    <div className="flex h-screen w-full bg-background overflow-hidden">
      {/* Sidebar */}
      <aside className="w-16 md:w-64 border-r border-border bg-card/50 flex flex-col justify-between backdrop-blur-sm z-10 transition-all">
        <div className="p-4 flex flex-col gap-4">
          <div className="flex items-center gap-3 px-2 py-4 mb-4">
            <div className="w-8 h-8 rounded-md bg-primary flex items-center justify-center shrink-0 shadow-sm">
              <FlaskConical className="w-5 h-5 text-primary-foreground" />
            </div>
            <span className="font-bold text-lg hidden md:block text-foreground tracking-tight">Фабрика Гипотез</span>
          </div>

          <nav className="flex flex-col gap-2">
            <Button
              variant={currentView === "generate" ? "secondary" : "ghost"}
              className={`justify-start gap-3 h-11 ${currentView === "generate" ? "font-semibold shadow-sm" : "text-muted-foreground"}`}
              onClick={() => onViewChange("generate")}
            >
              <FlaskConical className="w-5 h-5 shrink-0" />
              <span className="hidden md:block">Генерация</span>
            </Button>
            <Button
              variant={currentView === "upload" ? "secondary" : "ghost"}
              className={`justify-start gap-3 h-11 ${currentView === "upload" ? "font-semibold shadow-sm" : "text-muted-foreground"}`}
              onClick={() => onViewChange("upload")}
            >
              <UploadCloud className="w-5 h-5 shrink-0" />
              <span className="hidden md:block">База знаний</span>
            </Button>
            
            <div className="my-2 border-t border-border/50"></div>
            
            <Button
              variant="ghost"
              className="justify-start gap-3 h-11 text-muted-foreground hover:text-foreground"
              onClick={() => window.open("http://localhost:7474", "_blank")}
            >
              <Database className="w-5 h-5 shrink-0" />
              <span className="hidden md:block">Neo4j Browser</span>
            </Button>
            <Button
              variant={currentView === "about" ? "secondary" : "ghost"}
              className={`justify-start gap-3 h-11 ${currentView === "about" ? "font-semibold shadow-sm" : "text-muted-foreground hover:text-foreground"}`}
              onClick={() => onViewChange("about")}
            >
              <Info className="w-5 h-5 shrink-0" />
              <span className="hidden md:block">О проекте</span>
            </Button>
          </nav>
        </div>

        <div className="p-4 flex flex-col gap-4">
          <Button 
            variant={isDemoMode ? "default" : "ghost"} 
            className={`justify-start gap-3 h-11 ${isDemoMode ? "bg-amber-500 hover:bg-amber-600 text-white" : "text-muted-foreground"}`}
            onClick={() => setIsDemoMode(!isDemoMode)}
          >
            <Wand2 className="w-5 h-5 shrink-0" />
            <span className="hidden md:block">Демо-режим {isDemoMode ? "ON" : "OFF"}</span>
          </Button>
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
