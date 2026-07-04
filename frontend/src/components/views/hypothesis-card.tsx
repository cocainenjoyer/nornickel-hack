import { useState, useRef, useEffect, useMemo, useCallback } from "react"
import { ChevronDown, FileText, AlertTriangle, Lightbulb, Activity, CheckCircle, Database, X, Info, Waypoints } from "lucide-react"
import ForceGraph2D from "react-force-graph-2d"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { Button } from "@/components/ui/button"
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible"
import { type Hypothesis } from "./generate-view"

interface HypothesisCardProps {
  hypothesis: Hypothesis
}

export function HypothesisCard({ hypothesis }: HypothesisCardProps) {
  const [isVerificationOpen, setIsVerificationOpen] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)
  const [graphDimensions, setGraphDimensions] = useState({ width: 600, height: 500 })
  const [selectedElement, setSelectedElement] = useState<{ type: 'node' | 'link', data: any } | null>(null)

  useEffect(() => {
    if (containerRef.current) {
      setGraphDimensions({
        width: containerRef.current.offsetWidth,
        height: 500,
      })
    }
    const handleResize = () => {
      if (containerRef.current) {
        setGraphDimensions({
          width: containerRef.current.offsetWidth,
          height: 500,
        })
      }
    }
    window.addEventListener("resize", handleResize)
    return () => window.removeEventListener("resize", handleResize)
  }, [])

  const graphData = useMemo(() => {
    const nodes = new Map()
    const links: any[] = []

    hypothesis.path.forEach((edge) => {
      if (!nodes.has(edge.from_entity)) {
        nodes.set(edge.from_entity, { id: edge.from_entity, label: edge.from_entity })
      }
      if (!nodes.has(edge.to_entity)) {
        nodes.set(edge.to_entity, { id: edge.to_entity, label: edge.to_entity })
      }
      links.push({
        source: edge.from_entity,
        target: edge.to_entity,
        name: edge.rel,
        value: edge.value,
        confidence: edge.confidence
      })
    })

    return {
      nodes: Array.from(nodes.values()),
      links: links
    }
  }, [hypothesis.path])

  const getUncertaintyColor = (level: string) => {
    switch (level) {
      case "low": return "bg-green-500/10 text-green-500 border-green-500/20"
      case "medium": return "bg-yellow-500/10 text-yellow-500 border-yellow-500/20"
      case "high": return "bg-red-500/10 text-red-500 border-red-500/20"
      default: return "bg-primary/10 text-primary border-primary/20"
    }
  }

  const getRelColor = (rel: string) => {
    switch (rel) {
      case "INCREASES": return "#22c55e"
      case "DECREASES": return "#ef4444"
      case "CONTAINS": return "#3b82f6"
      case "AFFECTS": return "#f59e0b"
      default: return "#9ca3af"
    }
  }

  const translateUncertainty = (u: string) => {
    const m: Record<string, string> = { low: "НИЗКАЯ", medium: "СРЕДНЯЯ", high: "ВЫСОКАЯ" }
    return m[u] || u.toUpperCase()
  }

  const paintNode = useCallback((node: any, ctx: CanvasRenderingContext2D, globalScale: number) => {
    const label = node.label
    const fontSize = Math.max(12 / globalScale, 4)
    ctx.font = `600 ${fontSize}px Inter, sans-serif`
    const textWidth = ctx.measureText(label).width
    
    // Draw circle
    ctx.beginPath()
    const radius = Math.max(textWidth / 2 + 10, 20)
    ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI, false)
    
    // Highlight if selected
    const isSelected = selectedElement?.type === 'node' && selectedElement.data.id === node.id
    ctx.fillStyle = isSelected ? '#3b82f6' : '#27272a' // blue-500 or zinc-800
    ctx.fill()
    ctx.strokeStyle = isSelected ? '#ffffff' : '#52525b'
    ctx.lineWidth = isSelected ? 3 / globalScale : 1.5 / globalScale
    ctx.stroke()

    // Draw text inside
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillStyle = '#ffffff'
    ctx.fillText(label, node.x, node.y)
    
    node.radius = radius // For collision/interaction
  }, [selectedElement])

  return (
    <Card className="bg-card border border-border shadow-sm overflow-hidden animate-in fade-in slide-in-from-bottom-4 duration-500 mb-8">
      <CardHeader className="pb-4 border-b border-border/50 bg-muted/20">
        <div className="flex items-start justify-between gap-4 flex-col sm:flex-row">
          <div className="space-y-2 flex-1">
            <div className="flex flex-wrap items-center gap-2 mb-1">
              <Badge variant="outline" className="px-2 py-0.5 font-mono">#{hypothesis.rank}</Badge>
              <Badge variant="outline" className={getUncertaintyColor(hypothesis.uncertainty.level)}>
                Неопределенность: {translateUncertainty(hypothesis.uncertainty.level)}
              </Badge>
              <Badge variant="secondary" className="font-mono bg-primary/5 border-primary/20">
                Скор: {hypothesis.score.toFixed(2)}
              </Badge>
            </div>
            <CardTitle className="text-2xl leading-tight font-bold">{hypothesis.title}</CardTitle>
          </div>
          
          <div className="flex shrink-0 text-xs text-muted-foreground w-full sm:w-56 flex-col gap-2">
            <div className="space-y-1">
              <div className="flex justify-between"><span>Уверенность</span><span className="font-mono">{hypothesis.score_breakdown.confidence.toFixed(2)}</span></div>
              <Progress value={hypothesis.score_breakdown.confidence * 100} className="h-1.5" />
            </div>
            <div className="space-y-1">
              <div className="flex justify-between"><span>Новизна</span><span className="font-mono">{hypothesis.score_breakdown.novelty.toFixed(2)}</span></div>
              <Progress value={hypothesis.score_breakdown.novelty * 100} className="h-1.5" />
            </div>
            <div className="space-y-1">
              <div className="flex justify-between"><span>Риск</span><span className="font-mono">{hypothesis.score_breakdown.risk.toFixed(2)}</span></div>
              <Progress value={hypothesis.score_breakdown.risk * 100} className="h-1.5" />
            </div>
          </div>
        </div>
      </CardHeader>
      
      <CardContent className="p-0">
        <div className="p-6 space-y-8">
          <div className="space-y-3">
            <h4 className="flex items-center gap-2 font-semibold text-sm text-muted-foreground uppercase tracking-wider">
              <Lightbulb className="w-4 h-4 text-yellow-500" /> Обоснование
            </h4>
            <p className="text-base leading-relaxed">{hypothesis.reasoning}</p>
          </div>

          {hypothesis.risks && (
            <div className="space-y-3 p-5 bg-destructive/5 rounded-xl border border-destructive/10">
              <h4 className="flex items-center gap-2 font-semibold text-sm text-destructive uppercase tracking-wider">
                <AlertTriangle className="w-4 h-4" /> Риски и Побочные эффекты
              </h4>
              <p className="text-sm text-destructive/90 leading-relaxed">{hypothesis.risks}</p>
            </div>
          )}

          <div className="grid md:grid-cols-2 gap-4">
            {hypothesis.uncertainty.factors.length > 0 && (
              <div className="space-y-3 border border-border rounded-xl p-5 bg-muted/10">
                <h5 className="font-semibold text-sm flex items-center gap-2 text-muted-foreground">
                  <Activity className="w-4 h-4"/> Факторы неопределенности
                </h5>
                <ul className="text-sm list-disc pl-4 space-y-1.5">
                  {hypothesis.uncertainty.factors.map((f, i) => <li key={i}>{f}</li>)}
                </ul>
              </div>
            )}
            {hypothesis.uncertainty.missing_data.length > 0 && (
              <div className="space-y-3 border border-border rounded-xl p-5 bg-muted/10">
                <h5 className="font-semibold text-sm flex items-center gap-2 text-muted-foreground">
                  <Database className="w-4 h-4"/> Недостающие данные
                </h5>
                <ul className="text-sm list-disc pl-4 space-y-1.5">
                  {hypothesis.uncertainty.missing_data.map((f, i) => <li key={i}>{f}</li>)}
                </ul>
              </div>
            )}
          </div>

          <Collapsible open={isVerificationOpen} onOpenChange={setIsVerificationOpen} className="border border-border rounded-xl overflow-hidden">
            <CollapsibleTrigger asChild>
              <Button variant="ghost" className="w-full justify-between rounded-none hover:bg-muted/50 p-5 h-auto">
                <span className="flex items-center gap-2 font-semibold"><CheckCircle className="w-5 h-5 text-green-500"/> План верификации</span>
                <ChevronDown className={`w-5 h-5 transition-transform duration-200 ${isVerificationOpen ? "rotate-180" : ""}`} />
              </Button>
            </CollapsibleTrigger>
            <CollapsibleContent className="p-5 pt-2 border-t border-border bg-muted/5 space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-sm">
                <div>
                  <span className="text-muted-foreground block text-xs uppercase mb-1.5 font-semibold tracking-wider">Тип эксперимента</span>
                  <span className="font-medium text-base">{hypothesis.verification.experiment_type}</span>
                </div>
                <div>
                  <span className="text-muted-foreground block text-xs uppercase mb-1.5 font-semibold tracking-wider">Оценка ресурсов</span>
                  <span className="font-medium text-base">{hypothesis.verification.estimated_resources}</span>
                </div>
                <div>
                  <span className="text-muted-foreground block text-xs uppercase mb-1.5 font-semibold tracking-wider">Критерии успеха</span>
                  <span className="text-green-600 dark:text-green-400 font-medium">{hypothesis.verification.success_criteria}</span>
                </div>
                <div>
                  <span className="text-muted-foreground block text-xs uppercase mb-1.5 font-semibold tracking-wider">Критерии провала</span>
                  <span className="text-red-600 dark:text-red-400 font-medium">{hypothesis.verification.failure_criteria}</span>
                </div>
              </div>
            </CollapsibleContent>
          </Collapsible>
        </div>

        {/* Neo4j Style Graph Explorer */}
        <div className="border-t border-border flex flex-col relative bg-[#18181b] dark:bg-[#09090b]">
          <div className="px-6 py-3 bg-black/40 border-b border-border/50 flex items-center justify-between z-10 absolute top-0 left-0 right-0">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground flex items-center gap-2">
              <Waypoints className="w-4 h-4" /> Граф вывода (Neo4j Style)
            </span>
          </div>
          
          <div ref={containerRef} className="w-full relative h-[500px] overflow-hidden">
            {graphDimensions.width > 0 && (
              <ForceGraph2D
                width={graphDimensions.width}
                height={graphDimensions.height}
                graphData={graphData}
                nodeRelSize={6}
                nodeCanvasObject={paintNode}
                nodePointerAreaPaint={(node: any, color, ctx) => {
                  ctx.fillStyle = color;
                  ctx.beginPath();
                  ctx.arc(node.x, node.y, node.radius || 20, 0, 2 * Math.PI, false);
                  ctx.fill();
                }}
                linkColor={(link: any) => getRelColor(link.name)}
                linkWidth={(link: any) => (selectedElement?.type === 'link' && selectedElement.data === link) ? 4 : (1 + (link.confidence || 0) * 3)}
                linkDirectionalArrowLength={5}
                linkDirectionalArrowRelPos={1}
                linkLabel={(link: any) => `${link.name} ${link.value ? `(${link.value})` : ''} - Conf: ${link.confidence}`}
                d3VelocityDecay={0.3}
                onNodeClick={(node) => setSelectedElement({ type: 'node', data: node })}
                onLinkClick={(link) => setSelectedElement({ type: 'link', data: link })}
                onBackgroundClick={() => setSelectedElement(null)}
              />
            )}
            
            {/* Side Panel Overlay */}
            {selectedElement && (
              <div className="absolute top-0 bottom-0 right-0 w-80 bg-background/95 backdrop-blur shadow-2xl border-l border-border/50 animate-in slide-in-from-right-full z-20 flex flex-col">
                <div className="p-4 border-b border-border/50 flex items-center justify-between bg-muted/20">
                  <span className="font-semibold text-sm flex items-center gap-2">
                    <Info className="w-4 h-4 text-primary" />
                    {selectedElement.type === 'node' ? 'Свойства узла' : 'Свойства связи'}
                  </span>
                  <Button variant="ghost" size="icon" className="h-6 w-6" onClick={() => setSelectedElement(null)}>
                    <X className="h-4 w-4" />
                  </Button>
                </div>
                <div className="p-5 flex-1 overflow-y-auto space-y-4">
                  {selectedElement.type === 'node' ? (
                    <>
                      <div>
                        <span className="text-xs text-muted-foreground uppercase tracking-wider mb-1 block">ID Сущности</span>
                        <div className="font-medium text-lg font-mono break-words">{selectedElement.data.id}</div>
                      </div>
                      <div>
                        <span className="text-xs text-muted-foreground uppercase tracking-wider mb-1 block">Тип узла</span>
                        <Badge variant="secondary">Entity</Badge>
                      </div>
                      <div className="p-3 bg-primary/5 rounded-lg border border-primary/10 mt-4 text-sm text-muted-foreground">
                        Узлы представляют сущности из вашей базы знаний (например, элементы, свойства, материалы).
                      </div>
                    </>
                  ) : (
                    <>
                      <div>
                        <span className="text-xs text-muted-foreground uppercase tracking-wider mb-1 block">Тип связи (Relationship)</span>
                        <Badge style={{ backgroundColor: getRelColor(selectedElement.data.name), color: '#fff' }} className="text-sm">
                          {selectedElement.data.name}
                        </Badge>
                      </div>
                      <div>
                        <span className="text-xs text-muted-foreground uppercase tracking-wider mb-1 block">Источник (Source)</span>
                        <div className="font-medium font-mono text-sm">{selectedElement.data.source.id || selectedElement.data.source}</div>
                      </div>
                      <div>
                        <span className="text-xs text-muted-foreground uppercase tracking-wider mb-1 block">Цель (Target)</span>
                        <div className="font-medium font-mono text-sm">{selectedElement.data.target.id || selectedElement.data.target}</div>
                      </div>
                      {selectedElement.data.value && (
                        <div>
                          <span className="text-xs text-muted-foreground uppercase tracking-wider mb-1 block">Значение (Value)</span>
                          <div className="font-medium text-lg text-primary">{selectedElement.data.value}</div>
                        </div>
                      )}
                      <div>
                        <span className="text-xs text-muted-foreground uppercase tracking-wider mb-1 block">Уверенность извлечения</span>
                        <div className="flex items-center gap-3 mt-1">
                          <Progress value={(selectedElement.data.confidence || 0) * 100} className="h-2 flex-1" />
                          <span className="text-sm font-mono">{selectedElement.data.confidence}</span>
                        </div>
                      </div>
                    </>
                  )}
                </div>
              </div>
            )}
            
            {/* Legend Overlay */}
            <div className="absolute bottom-4 left-4 flex gap-3 text-[10px] uppercase font-mono bg-background/80 px-3 py-2 rounded-lg border border-border shadow-sm backdrop-blur-md z-10">
              <span className="flex items-center gap-1.5"><div className="w-2 h-2 rounded-full bg-green-500"></div> INCREASES</span>
              <span className="flex items-center gap-1.5"><div className="w-2 h-2 rounded-full bg-red-500"></div> DECREASES</span>
              <span className="flex items-center gap-1.5"><div className="w-2 h-2 rounded-full bg-blue-500"></div> CONTAINS</span>
              <span className="flex items-center gap-1.5"><div className="w-2 h-2 rounded-full bg-amber-500"></div> AFFECTS</span>
            </div>
          </div>
        </div>

        <div className="px-6 py-5 bg-muted/10 flex flex-wrap gap-2 items-center">
          <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mr-2 flex items-center gap-2">
            <FileText className="w-4 h-4" /> Источники:
          </span>
          {hypothesis.sources.map((source, i) => (
            <Badge key={i} variant="outline" className="bg-background hover:bg-muted text-xs font-normal px-3 py-1.5 transition-colors cursor-pointer border-primary/20 hover:border-primary/50">
              {source.filename} (стр. {source.page})
            </Badge>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}
