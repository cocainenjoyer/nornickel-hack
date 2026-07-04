import { ScrollArea } from "@/components/ui/scroll-area"

export function AboutView() {
  return (
    <ScrollArea className="flex-1">
      <div className="max-w-4xl mx-auto p-8 py-16 animate-in fade-in duration-500">
        
        <div className="grid grid-cols-1 md:grid-cols-[260px_1fr] gap-10 items-center bg-card border border-border p-8 rounded-3xl shadow-sm mb-8">
          
          <div className="w-[260px] h-[260px] rounded-3xl overflow-hidden border-4 border-primary shadow-lg mx-auto md:mx-0">
            <img src="/assets/team.svg" alt="Команда" className="w-full h-full object-cover bg-accent/10" />
          </div>

          <div className="flex flex-col">
            <h1 className="text-3xl font-black uppercase tracking-tight text-foreground mb-4">Команда «Гипотеза+»</h1>
            <div className="self-start px-4 py-1.5 rounded-full bg-secondary text-secondary-foreground text-sm font-bold mb-6">
              AI Engineering
            </div>
            <p className="text-lg text-muted-foreground font-medium leading-relaxed mb-8 max-w-[60ch]">
              Мы объединяем мощь больших языковых моделей (LLM), графы знаний (Neo4j) и агентный подход, чтобы превратить разрозненные данные R&D Норникеля в непрерывный конвейер точных и обоснованных гипотез.
            </p>
            
            <div className="flex items-center gap-4 bg-muted/30 p-4 rounded-2xl border border-border/50">
              <img src="/assets/mascot.svg" alt="Mascot" className="w-14 h-14 rounded-full object-cover border-2 border-primary bg-background" />
              <span className="font-bold text-foreground">Ваш маскот готов к работе!</span>
            </div>
          </div>
        </div>
        
      </div>
    </ScrollArea>
  )
}
