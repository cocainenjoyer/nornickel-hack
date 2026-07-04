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

export function GenerateView({ isDemoMode = false }: { isDemoMode?: boolean }) {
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
    
    if (isDemoMode) {
      setTimeout(() => {
        setResults([
          {
            rank: 1,
            score: 0.89,
            score_breakdown: { confidence: 0.92, novelty: 0.75, risk: 0.40 },
            title: "Гипотеза: Снижение дозировки ксантогената повысит селективность разделения пентландита и пирротина",
            reasoning: "Предполагается, что избыточный расход собирателя (бутилового ксантогената калия) при флотации вкрапленных руд приводит к неселективной гидрофобизации пирротина, что увеличивает его переход в концентрат и разубоживает продукт. Если снизить дозировку на 10-15 г/т, это позволит депрессировать часть пирротина без потерь пентландита, увеличив содержание никеля в черновом концентрате на 1.2-1.5%.",
            risks: "Возможное снижение извлечения платиноидов (МПГ); риск нестабильности пенного слоя при колебаниях производительности.",
            uncertainty: {
              level: "medium",
              factors: ["Влияние изменения реагентного режима на извлечение МПГ", "Скорость окисления поверхности минералов в текущих условиях"],
              missing_data: ["Данные по флотируемости минералов платиновой группы при сниженном расходе собирателя"]
            },
            verification: {
              experiment_type: "Лабораторные флотационные опыты по открытому циклу",
              success_criteria: "Прирост содержания Ni > 1.0% при сохранении извлечения",
              failure_criteria: "Падение извлечения МПГ более чем на 0.5%",
              estimated_resources: "2 недели лабораторных тестов, 50 кг пробы руды"
            },
            path: [
              { source: "Ксантогенат калия", relation: "INCREASES", target: "Флотируемость пирротина" },
              { source: "Флотируемость пирротина", relation: "DECREASES", target: "Качество концентрата" }
            ],
            sources: [
              { text: "Оптимизация реагентного режима для вкрапленных руд...", filename: "Отчет_ОФ_2024.pdf", page: 12 },
              { text: "Исследование флотируемости пирротин-содержащих руд", filename: "НИР_Флотация_2023.docx", page: 45 }
            ]
          },
          {
            rank: 2,
            score: 0.76,
            score_breakdown: { confidence: 0.80, novelty: 0.85, risk: 0.65 },
            title: "Гипотеза: Предварительная аэрация кислородом ускорит пассивацию пирротина",
            reasoning: "Если перед основной флотацией подавать технический кислород в пульпу, то на поверхности пирротина быстрее образуется гидрофильная пленка гидроксида железа. В отличие от пентландита, пирротин окисляется быстрее. Это усилит депрессию пирротина и позволит повысить качество никелевого концентрата на 0.8-1.0%.",
            risks: "Высокие капитальные затраты на установку кислородной станции.",
            uncertainty: {
              level: "high",
              factors: ["Точное время аэрации для достижения оптимума", "Коррозия оборудования"],
              missing_data: ["Степень окисления минералов в реальных условиях фабрики"]
            },
            verification: {
              experiment_type: "Полупромышленные испытания с модульной кислородной установкой",
              success_criteria: "Повышение содержания никеля в черновом концентрате на 1.0% без потери извлечения",
              failure_criteria: "Отсутствие значимого прироста или сильная коррозия контрольных образцов",
              estimated_resources: "3 месяца, аренда оборудования, 500 тыс. руб."
            },
            path: [
              { source: "Кислород", relation: "OXIDIZES", target: "Пирротин" },
              { source: "Окисление пирротина", relation: "INCREASES", target: "Качество никелевого концентрата" }
            ],
            sources: [
              { text: "Применение аэрации в процессах флотации полиметаллических руд", filename: "Статья_Горный_журнал.pdf", page: 3 }
            ]
          }
        ])
        setLoading(false)
        toast.success("Гипотезы сгенерированы (Демо-режим)")
      }, 3000)
      return
    }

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
            <div className="flex flex-col items-center justify-center h-[60vh] text-center">
              <div className="relative mb-8 animate-in zoom-in duration-500">
                <div className="w-48 h-48 rounded-full border-4 border-primary overflow-hidden shadow-xl bg-card">
                  <img src="/assets/mascot.svg" alt="Mascot" className="w-full h-full object-cover" />
                </div>
                <div className="absolute -bottom-4 left-1/2 -translate-x-1/2 bg-foreground text-background text-xs font-bold px-4 py-1.5 rounded-full shadow-lg whitespace-nowrap">
                  Ваш маскот
                </div>
              </div>
              <h2 className="text-2xl font-semibold mb-2 text-foreground">Какую гипотезу мы будем исследовать?</h2>
              <p className="text-muted-foreground max-w-md">Введите целевой KPI или проблему, например "Снизить потери в хвостах на 15%"</p>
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

      <div className="absolute bottom-4 left-4 right-4 md:bottom-8 md:left-1/2 md:-translate-x-1/2 md:w-[800px] bg-background/80 backdrop-blur-md border border-border p-4 rounded-2xl shadow-lg z-10">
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
