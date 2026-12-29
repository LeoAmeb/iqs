"use client"

import { useState } from "react"
import { Trash2 } from "lucide-react"
import { useForm } from "react-hook-form"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Separator } from "@/components/ui/separator"
import { Skeleton } from "@/components/ui/skeleton"
import {
  useCapacidadSemanal,
  useCrearDiasNoLaborables,
  useDeleteDiaNoLaborable,
  useDiasNoLaborables,
  useUpdateCapacidadSemanal,
} from "@/hooks/use-agenda"
import { isoLocal } from "@/lib/agenda"
import type { CapacidadSemanal, DiaSemana } from "@/types"

const DIAS: { id: DiaSemana; label: string }[] = [
  { id: "lunes", label: "Lunes" },
  { id: "martes", label: "Martes" },
  { id: "miercoles", label: "Miércoles" },
  { id: "jueves", label: "Jueves" },
  { id: "viernes", label: "Viernes" },
  { id: "sabado", label: "Sábado" },
  { id: "domingo", label: "Domingo" },
]

export function CapacidadAgenda() {
  const { data, isLoading, isError } = useCapacidadSemanal()
  const actualizar = useUpdateCapacidadSemanal()
  const { register, handleSubmit } = useForm<CapacidadSemanal>({ values: data })

  if (isLoading) return <Skeleton className="h-48 w-full" />
  // Solo administradores pueden consultarla
  if (isError) return null

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Capacidad de trabajo</CardTitle>
        <p className="text-sm text-muted-foreground">
          Horas disponibles por día. Un día en 0 se considera no laborable.
        </p>
      </CardHeader>
      <CardContent className="space-y-5">
        <form onSubmit={handleSubmit((d) => actualizar.mutate(d))} className="space-y-4">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-7">
            {DIAS.map(({ id, label }) => (
              <div key={id} className="space-y-2">
                <Label htmlFor={`capacidad-${id}`}>{label}</Label>
                <Input id={`capacidad-${id}`} type="number" min={0} max={999} step={0.25} required {...register(id)} />
              </div>
            ))}
          </div>
          <Button type="submit" disabled={actualizar.isPending}>
            {actualizar.isPending ? "Guardando..." : "Guardar capacidad"}
          </Button>
        </form>
        <Separator />
        <DiasNoLaborables />
      </CardContent>
    </Card>
  )
}

function DiasNoLaborables() {
  const { data: dias } = useDiasNoLaborables(isoLocal(new Date()))
  const crear = useCrearDiasNoLaborables()
  const eliminar = useDeleteDiaNoLaborable()
  const [fecha, setFecha] = useState("")
  const [hasta, setHasta] = useState("")
  const [motivo, setMotivo] = useState("")

  function agregar(e: React.FormEvent) {
    e.preventDefault()
    crear.mutate(
      { fecha, hasta: hasta || undefined, motivo },
      { onSuccess: () => { setFecha(""); setHasta(""); setMotivo("") } }
    )
  }

  return (
    <div className="space-y-3">
      <div>
        <h3 className="text-sm font-semibold">Días no laborables</h3>
        <p className="text-sm text-muted-foreground">Festivos, vacaciones u otros días sin trabajo.</p>
      </div>
      <form onSubmit={agregar} className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_2fr_auto]">
        <div className="space-y-2">
          <Label htmlFor="descanso-fecha">Desde</Label>
          <Input id="descanso-fecha" type="date" required value={fecha} onChange={(e) => setFecha(e.target.value)} />
        </div>
        <div className="space-y-2">
          <Label htmlFor="descanso-hasta">Hasta (opcional)</Label>
          <Input id="descanso-hasta" type="date" min={fecha} value={hasta} onChange={(e) => setHasta(e.target.value)} />
        </div>
        <div className="space-y-2">
          <Label htmlFor="descanso-motivo">Motivo</Label>
          <Input
            id="descanso-motivo"
            maxLength={120}
            placeholder="Ej. Vacaciones"
            value={motivo}
            onChange={(e) => setMotivo(e.target.value)}
          />
        </div>
        <Button type="submit" variant="outline" disabled={crear.isPending}>
          Agregar
        </Button>
      </form>
      {dias?.length === 0 && <p className="text-sm text-muted-foreground">No hay días próximos registrados.</p>}
      {!!dias?.length && (
        <ul className="max-h-60 divide-y overflow-auto rounded-md border">
          {dias.map((d) => (
            <li key={d.id} className="flex items-center gap-3 px-3 py-1.5 text-sm">
              <span className="font-mono text-xs">{d.fecha}</span>
              <span className="min-w-0 flex-1 truncate">{d.motivo || "Sin motivo"}</span>
              <Button
                size="icon"
                variant="ghost"
                aria-label={`Eliminar ${d.fecha}`}
                disabled={eliminar.isPending}
                onClick={() => eliminar.mutate(d.id)}
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
