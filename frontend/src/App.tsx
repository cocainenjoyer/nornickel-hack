import { ThemeProvider } from "@/components/theme-provider"
import { Layout } from "@/components/layout"
import { GenerateView } from "@/components/views/generate-view"
import { UploadView } from "@/components/views/upload-view"
import { AboutView } from "@/components/views/about-view"
import { useState } from "react"
import { Toaster } from "@/components/ui/sonner"

export type ViewType = "generate" | "upload" | "about"

function App() {
  const [currentView, setCurrentView] = useState<ViewType>("generate")
  const [isDemoMode, setIsDemoMode] = useState(false)

  return (
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
      <Layout currentView={currentView} onViewChange={setCurrentView} isDemoMode={isDemoMode} setIsDemoMode={setIsDemoMode}>
        {currentView === "generate" && <GenerateView isDemoMode={isDemoMode} />}
        {currentView === "upload" && <UploadView />}
        {currentView === "about" && <AboutView />}
      </Layout>
      <Toaster />
    </ThemeProvider>
  )
}

export default App
