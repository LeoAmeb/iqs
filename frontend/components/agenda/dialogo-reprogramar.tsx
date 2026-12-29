"use client"

import { useState } from "react"
import { AvisoDisponibilidad } from "@/components/agenda/aviso-disponibilidad"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useUpdatePedido } from "@/hooks/use-pedidos"
import { formatoHora } from "@/lib/agenda"

export interface PedidoReprogramable {
  id: number
  folio: number
  nombre_cliente: string
  fecha_entrega: string | null
  hora_entrega: string | null
  listo_dia_antes: boolean
  /** Horas de trabajo que faltan por hacer */
  horas: number
  sin_horas: boolean
}

export function DialogoReprogramar({
  pedido,
  onClose,
}: {
  pedido: PedidoReprogramable
  onClose: () => void
}) {
  const actualizar = useUpdatePedido(pedido.id)
  const [fecha, setFecha] = useState(pedido.fecha_entrega ?? "")
  const [hora, setHora] = useState(pedido.hora_entrega ? formatoHora(pedido.hora_entrega) : "")
  const [listoDiaAntes, setListoDiaAntes] = useState(pedido.listo_dia_antes)

  function guardar(e: React.FormEvent) {
    e.preventDefault()
    actualizar.mutate(
      { fecha_entrega: fecha, hora_entrega: hora || null, listo_dia_antes: listoDiaAntes },
      { onSuccess: onClose }
    )
  }

  return (
    <Dialog open onOpenChange={(open) => { if (!open) onClose() }}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Reprogramar pedido #{String(pedido.folio).padStart(4, "0")}</DialogTitle>
        </DialogHeader>
        <form onSubmit={guardar} className="space-y-4">
          <p className="text-sm text-muted-foreground">{pedido.nombre_cliente}</p>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-2">
              <Label htmlFor="reprogramar-fecha">Fecha de entrega</Label>
              <Input
                id="reprogramar-fecha"
                type="date"
                required
                value={fecha}
                onChange={(e) => setFecha(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="reprogramar-hora">Hora</Label>
              <Input id="reprogramar-hora" type="time" value={hora} onChange={(e) => setHora(e.target.value)} />
            </div>
          </div>
          <div className="flex items-start gap-2">
            <Checkbox
              id="reprogramar-listo"
              className="mt-0.5"
              checked={listoDiaAntes}
              onCheckedChange={(v) => setListoDiaAntes(v === true)}
            />
            <Label htmlFor="reprogramar-listo" className="text-sm font-normal leading-snug">
              Debe quedar listo un día antes (pintura, secado…)
            </Label>
          </div>
          <AvisoDisponibilidad
            fecha={fecha}
            horas={pedido.horas}
            faltanHoras={pedido.sin_horas}
            listoDiaAntes={listoDiaAntes}
            excluirPedido={pedido.id}
            onUsarFecha={setFecha}
          />
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              Cancelar
            </Button>
            <Button type="submit" disabled={!fecha || actualizar.isPending}>
              {actualizar.isPending ? "Guardando..." : "Guardar"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
