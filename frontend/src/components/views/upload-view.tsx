import { useState, useCallback } from "react"
import { UploadCloud, File, Loader2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"
import { toast } from "sonner"
import axios from "axios"

export function UploadView() {
  const [isDragging, setIsDragging] = useState(false)
  const [files, setFiles] = useState<File[]>([])
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [statusText, setStatusText] = useState("")

  const handleDrag = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    if (e.type === "dragenter" || e.type === "dragover") {
      setIsDragging(true)
    } else if (e.type === "dragleave") {
      setIsDragging(false)
    }
  }, [])

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      setFiles((prev) => [...prev, ...Array.from(e.dataTransfer.files)])
    }
  }, [])

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      setFiles((prev) => [...prev, ...Array.from(e.target.files!)])
    }
  }

  const handleUpload = async () => {
    if (files.length === 0) return
    setUploading(true)
    setProgress(10)
    setStatusText("Отправка файлов...")

    try {
      // 1. Отправка файлов на бекенд
      const formData = new FormData()
      files.forEach((file) => formData.append("files", file))

      const res = await axios.post("/api/v1/documents/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })

      const taskId = res.data.task_id
      setProgress(30)
      setStatusText("Индексация документов...")

      // 2. Поллинг статуса задачи
      const pollStatus = () => new Promise<void>((resolve, reject) => {
        const interval = setInterval(async () => {
          try {
            const statusRes = await axios.get(`/api/v1/documents/status/${taskId}`)
            const { status: taskStatus, stats } = statusRes.data

            if (taskStatus === "processing") {
              setProgress((p) => Math.min(p + 5, 90))
              setStatusText("Извлечение знаний из документов...")
            } else if (taskStatus === "completed") {
              clearInterval(interval)
              setProgress(100)
              const nodesCount = stats?.nodes_created ?? 0
              const relsCount = stats?.relationships_created ?? 0
              toast.success(`Документы проиндексированы: ${nodesCount} сущностей, ${relsCount} связей`)
              setFiles([])
              resolve()
            } else if (taskStatus === "failed") {
              clearInterval(interval)
              const errors = stats?.errors?.join("; ") || "Неизвестная ошибка"
              toast.error("Ошибка индексации: " + errors)
              reject(new Error(errors))
            }
          } catch (err) {
            clearInterval(interval)
            toast.error("Ошибка сети при проверке статуса")
            reject(err)
          }
        }, 2000)
      })

      await pollStatus()
    } catch (err: any) {
      if (err?.response?.data?.detail) {
        toast.error(err.response.data.detail)
      }
    } finally {
      setUploading(false)
      setProgress(0)
      setStatusText("")
    }
  }

  return (
    <div className="flex-1 overflow-y-auto p-8 flex justify-center">
      <div className="w-full max-w-3xl flex flex-col gap-8">
        <div>
          <h1 className="text-3xl font-bold tracking-tight mb-2">Загрузка документов</h1>
          <p className="text-muted-foreground">
            Загрузите файлы PDF, DOCX или XLSX для обогащения графа знаний.
          </p>
        </div>

        <Card 
          className={`border-2 border-dashed flex flex-col items-center justify-center p-12 transition-all ${
            isDragging ? "border-primary bg-primary/5 scale-[1.02]" : "border-border hover:border-primary/50 hover:bg-card/50"
          }`}
          onDragEnter={handleDrag}
          onDragLeave={handleDrag}
          onDragOver={handleDrag}
          onDrop={handleDrop}
        >
          <div className="w-16 h-16 rounded-full bg-primary/10 flex items-center justify-center mb-6">
            <UploadCloud className="w-8 h-8 text-primary" />
          </div>
          <h3 className="text-xl font-semibold mb-2">Перетащите файлы сюда</h3>
          <p className="text-muted-foreground text-sm mb-6 text-center max-w-xs">
            Поддерживаются файлы PDF, DOCX и XLSX. Максимальный размер 50 МБ.
          </p>
          <div className="relative">
            <Button variant="secondary">Выбрать файлы</Button>
            <input 
              type="file" 
              multiple 
              className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
              onChange={handleFileSelect}
              accept=".pdf,.docx,.xlsx"
            />
          </div>
        </Card>

        {files.length > 0 && (
          <div className="flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h4 className="font-semibold text-lg">Выбранные файлы ({files.length})</h4>
              <Button onClick={handleUpload} disabled={uploading}>
                {uploading && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                {uploading ? "Загрузка..." : "Загрузить все"}
              </Button>
            </div>
            
            {uploading && (
              <div className="flex flex-col gap-2">
                <Progress value={progress} className="h-2" />
                {statusText && (
                  <p className="text-sm text-muted-foreground animate-pulse">{statusText}</p>
                )}
              </div>
            )}

            <div className="grid gap-3">
              {files.map((file, i) => (
                <Card key={i} className="p-4 flex items-center justify-between bg-card/50 border-white/5">
                  <div className="flex items-center gap-3 overflow-hidden">
                    <File className="w-5 h-5 text-muted-foreground shrink-0" />
                    <span className="truncate font-medium text-sm">{file.name}</span>
                  </div>
                  <span className="text-xs text-muted-foreground shrink-0">
                    {(file.size / 1024 / 1024).toFixed(2)} MB
                  </span>
                </Card>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
