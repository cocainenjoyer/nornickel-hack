import { useState } from "react"
import { Send, Settings2, Loader2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Slider } from "@/components/ui/slider"
import { HypothesisCard } from "./hypothesis-card"
import axios from "axios"
import { toast } from "sonner"

export type Hypothesis = {
  rank: number
  score: number
  score_breakdown: { confidence: number; novelty: number; risk: number }
  title: string
  reasoning: string
  risks: string
  uncertainty: {
    level: "low" | "medium" | "high"
    factors: string[]
    missing_data: string[]
  }
  verification: {
    experiment_type: string
    success_criteria: string
    failure_criteria: string
    estimated_resources: string
  }
  path: any[]
  sources: { text: string; filename: string; page: number }[]
}

export function GenerateView() {
  const [query, setQuery] = useState("")
  const [showSettings, setShowSettings] = useState(false)
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState<Hypothesis[]>([])
  
  const [weights, setWeights] = useState({
    w1: 0.40,
    w2: 0.35,
    w3: 0.25
  })

  // Conversion for slider (0-100) vs internal weights (0.0-1.0)
  const getSliderVal = (w: number) => Math.round(w * 100)
  const setSliderVal = (key: "w1" | "w2" | "w3", val: number) => {
    setWeights(p => ({ ...p, [key]: val / 100 }))
  }

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!query.trim()) return

    setLoading(true)
    setResults([])
    
    try {
      const res = await axios.post("/api/v1/hypotheses/generate", {
        query,
        weights: {
          w1: weights.w1,
          w2: weights.w2,
          w3: weights.w3
        },
        similarity_threshold: 0.85
      })
      
      const taskId = res.data.task_id
      
      const interval = setInterval(async () => {
        try {
          const statusRes = await axios.get(`/api/v1/hypotheses/status/${taskId}`)
          const { status, result, error } = statusRes.data
          
          if (status === "completed") {
            clearInterval(interval)
            setResults(result?.hypotheses || [])
            setLoading(false)
            if (result?.hypotheses?.length === 0) {
               toast.info("Гипотезы не найдены.")
            }
          } else if (status === "failed") {
            clearInterval(interval)
            toast.error("Ошибка при генерации: " + (error || "Неизвестная ошибка"))
            setLoading(false)
          }
        } catch (err) {
          clearInterval(interval)
          toast.error("Ошибка сети при проверке статуса")
          setLoading(false)
        }
      }, 2000)
      
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Ошибка при отправке запроса на бэкенд")
      setLoading(false)
    }
  }

  return (
    <div className="flex flex-col h-full relative">
      <ScrollArea className="flex-1 p-4 md:p-8 pb-32">
        <div className="max-w-7xl mx-auto flex flex-col gap-6">
          {!loading && results.length === 0 && (
            <div className="flex flex-col items-center justify-center h-[50vh] text-center opacity-50">
              <h2 className="text-2xl font-semibold mb-2">Какую гипотезу мы будем исследовать?</h2>
              <p>Введите целевой KPI или проблему, например "Снизить потери в хвостах на 15%"</p>
            </div>
          )}

          {loading && (
            <div className="flex flex-col items-center justify-center h-[50vh] text-center text-muted-foreground animate-pulse">
              <Loader2 className="h-8 w-8 animate-spin mb-4" />
              <p>Анализируем граф знаний и синтезируем гипотезы...</p>
            </div>
          )}

          {!loading && results.map((hyp, i) => (
            <HypothesisCard key={i} hypothesis={hyp} />
          ))}
        </div>
      </ScrollArea>

      <div className="absolute bottom-0 left-0 right-0 bg-background/80 backdrop-blur-md border-t border-border p-4">
        <div className="max-w-7xl mx-auto flex flex-col gap-4">
          
          {showSettings && (
            <div className="p-4 bg-card/50 border border-border rounded-xl flex flex-col md:flex-row gap-6 animate-in slide-in-from-bottom-2">
              <div className="flex-1 space-y-3">
                <div className="flex justify-between text-sm">
                  <span>Уверенность (w1)</span>
                  <span className="text-muted-foreground">{getSliderVal(weights.w1)}%</span>
                </div>
                <Slider 
                  value={[getSliderVal(weights.w1)]} 
                  onValueChange={(v: number[]) => setSliderVal("w1", v[0])} 
                  max={100} step={5} 
                />
              </div>
              <div className="flex-1 space-y-3">
                <div className="flex justify-between text-sm">
                  <span>Новизна (w2)</span>
                  <span className="text-muted-foreground">{getSliderVal(weights.w2)}%</span>
                </div>
                <Slider 
                  value={[getSliderVal(weights.w2)]} 
                  onValueChange={(v: number[]) => setSliderVal("w2", v[0])} 
                  max={100} step={5} 
                />
              </div>
              <div className="flex-1 space-y-3">
                <div className="flex justify-between text-sm">
                  <span>Штраф за риск (w3)</span>
                  <span className="text-muted-foreground">{getSliderVal(weights.w3)}%</span>
                </div>
                <Slider 
                  value={[getSliderVal(weights.w3)]} 
                  onValueChange={(v: number[]) => setSliderVal("w3", v[0])} 
                  max={100} step={5} 
                />
              </div>
            </div>
          )}

          <form onSubmit={handleGenerate} className="flex gap-2 items-end">
            <Button 
              type="button" 
              variant="outline" 
              size="icon" 
              className={`h-14 w-14 shrink-0 rounded-xl transition-colors ${showSettings ? "bg-secondary" : ""}`}
              onClick={() => setShowSettings(!showSettings)}
            >
              <Settings2 className="h-5 w-5" />
            </Button>
            <div className="relative flex-1">
              <Input
                value={query}
                onChange={(e: React.ChangeEvent<HTMLInputElement>) => setQuery(e.target.value)}
                placeholder="Целевое свойство или проблема (напр. повысить предел текучести...)"
                className="h-14 rounded-xl pl-4 pr-14 text-base bg-card/50 border-white/10 focus-visible:ring-1 focus-visible:ring-primary shadow-sm"
              />
              <Button 
                type="submit" 
                size="icon" 
                disabled={!query.trim() || loading}
                className="absolute right-2 top-2 h-10 w-10 rounded-lg"
              >
                <Send className="h-4 w-4" />
              </Button>
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}
