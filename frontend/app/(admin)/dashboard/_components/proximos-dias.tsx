"use client"

import Link from "next/link"
import { addDays } from "date-fns"
import { CalendarDays } from "lucide-react"
import { BarraCarga } from "@/components/agenda/barra-carga"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { useCalendario } from "@/hooks/use-agenda"
import { useHasPermission } from "@/hooks/use-has-permission"
import { NIVEL_CARGA, fechaCorta, formatoHoras, isoLocal } from "@/lib/agenda"
import { PERMISSIONS } from "@/lib/permissions"
import { cn } from "@/lib/utils"

export function ProximosDias() {
  const puedeVer = useHasPermission(PERMISSIONS.PEDIDOS.VIEW)
  const hoy = new Date()
  const { data, isError } = useCalendario(isoLocal(hoy), isoLocal(addDays(hoy, 6)), puedeVer)

  if (!puedeVer) return null

  return (
    <Card>
      <CardHeader className="flex flex-row items-center gap-2 space-y-0">
        <CalendarDays className="h-5 w-5 text-muted-foreground" />
        <CardTitle className="flex-1">Próximos 7 días</CardTitle>
        <Link href="/pedidos?vista=calendario" className="text-sm text-muted-foreground hover:underline">
          Ver calendario
        </Link>
      </CardHeader>
      <CardContent>
        {isError ? (
          <p className="text-sm text-muted-foreground">No se pudo cargar la agenda.</p>
        ) : (
          <div className="grid gap-2 sm:grid-cols-4 xl:grid-cols-7">
            {!data
              ? Array.from({ length: 7 }, (_, i) => <Skeleton key={i} className="h-20" />)
              : data.map((dia, i) => (
                  <Link
                    key={dia.fecha}
                    href={`/pedidos?vista=calendario&fecha=${dia.fecha}`}
                    className={cn(
                      "space-y-1.5 rounded-md border p-2.5 transition-colors hover:bg-muted/60",
                      !dia.laborable && "bg-muted/40"
                    )}
                  >
                    <p className="text-xs text-muted-foreground first-letter:uppercase">
                      {i === 0 ? "Hoy" : fechaCorta(dia.fecha)}
                    </p>
                    <p className="text-sm font-medium">
                      {dia.entregas.length} {dia.entregas.length === 1 ? "entrega" : "entregas"}
                    </p>
                    {dia.laborable && <BarraCarga dia={dia} />}
                    <p className={cn("text-xs", NIVEL_CARGA[dia.nivel].texto)}>
                      {NIVEL_CARGA[dia.nivel].label}
                      {dia.laborable && ` · ${formatoHoras(dia.horas_ocupadas)} de ${formatoHoras(dia.capacidad)}`}
                    </p>
                  </Link>
                ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
