"use client"

import { useState } from "react"
import { AreaTexto } from "@/components/area-texto"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useUpdateCotizacion } from "@/hooks/use-pedidos"
import { isoLocal } from "@/lib/agenda"
import type { Cotizacion } from "@/types"

export function DialogoEditarDocumento({
  cotizacion,
  onClose,
}: {
  cotizacion: Cotizacion
  onClose: () => void
}) {
  const actualizar = useUpdateCotizacion(cotizacion.id)
  const [validez, setValidez] = useState(cotizacion.fecha_validez ?? "")
  const [notas, setNotas] = useState(cotizacion.notas)
  const cambioValidez = validez !== "" && validez !== cotizacion.fecha_validez

  function guardar(e: React.FormEvent) {
    e.preventDefault()
    // La fecha solo se manda si cambió: una ya vencida no impide corregir las notas
    actualizar.mutate(
      { notas, ...(cambioValidez && { fecha_validez: validez }) },
      { onSuccess: onClose }
    )
  }

  return (
    <Dialog open onOpenChange={(open) => { if (!open) onClose() }}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Validez y notas</DialogTitle>
        </DialogHeader>
        <form onSubmit={guardar} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="editar-validez">Válida hasta</Label>
            <Input
              id="editar-validez"
              type="date"
              min={cambioValidez ? isoLocal(new Date()) : undefined}
              value={validez}
              onChange={(e) => setValidez(e.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="editar-notas">Notas</Label>
            <AreaTexto id="editar-notas" value={notas} onChange={(e) => setNotas(e.target.value)} />
            <p className="text-xs text-muted-foreground">El cliente las verá en el documento.</p>
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              Cancelar
            </Button>
            <Button type="submit" disabled={actualizar.isPending}>
              {actualizar.isPending ? "Guardando..." : "Guardar"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
