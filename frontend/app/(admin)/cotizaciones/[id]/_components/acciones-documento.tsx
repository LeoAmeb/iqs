"use client"

import { useEffect, useState } from "react"
import { Download, Share2 } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { usePdfCotizacion } from "@/hooks/use-documento-cotizacion"

function descargar(archivo: File) {
  const url = URL.createObjectURL(archivo)
  const enlace = document.createElement("a")
  enlace.href = url
  enlace.download = archivo.name
  enlace.click()
  // Liberarla de inmediato cancela la descarga en algunos navegadores
  setTimeout(() => URL.revokeObjectURL(url), 10_000)
}

async function compartir(archivo: File) {
  try {
    await navigator.share({ files: [archivo], title: archivo.name })
  } catch (error) {
    const nombre = error instanceof DOMException ? error.name : ""
    if (nombre === "AbortError") return // la persona cerró el menú
    if (nombre === "NotAllowedError") {
      // Al generar el PDF expiró el permiso del toque original: hace falta otro
      toast("Documento listo", { action: { label: "Compartir", onClick: () => void compartir(archivo) } })
      return
    }
    descargar(archivo)
  }
}

export function AccionesDocumento({ id, folio }: { id: number; folio: string }) {
  const pdf = usePdfCotizacion(id, folio)
  const [puedeCompartir, setPuedeCompartir] = useState(false)

  // En un efecto porque `navigator` no existe al renderizar en el servidor
  useEffect(() => {
    const prueba = new File([""], "prueba.pdf", { type: "application/pdf" })
    setPuedeCompartir(!!navigator.canShare?.({ files: [prueba] }))
  }, [])

  return (
    <>
      <Button
        size="sm"
        variant={puedeCompartir ? "outline" : "default"}
        disabled={pdf.isPending}
        onClick={() => pdf.mutate(undefined, { onSuccess: descargar })}
      >
        <Download className="h-4 w-4 mr-1.5" /> {pdf.isPending ? "Generando..." : "Descargar PDF"}
      </Button>
      {puedeCompartir && (
        <Button size="sm" disabled={pdf.isPending} onClick={() => pdf.mutate(undefined, { onSuccess: compartir })}>
          <Share2 className="h-4 w-4 mr-1.5" /> Compartir
        </Button>
      )}
    </>
  )
}
