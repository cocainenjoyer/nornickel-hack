import { ThemeProvider } from "@/components/theme-provider"
import { Layout } from "@/components/layout"
import { GenerateView } from "@/components/views/generate-view"
import { UploadView } from "@/components/views/upload-view"
import { useState } from "react"
import { Toaster } from "@/components/ui/sonner"

function App() {
  const [currentView, setCurrentView] = useState<"generate" | "upload">("generate")

  return (
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
      <Layout currentView={currentView} onViewChange={setCurrentView}>
        {currentView === "generate" ? <GenerateView /> : <UploadView />}
      </Layout>
      <Toaster />
    </ThemeProvider>
  )
}

export default App
