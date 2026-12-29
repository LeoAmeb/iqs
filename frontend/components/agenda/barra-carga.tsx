import { NIVEL_CARGA } from "@/lib/agenda"
import { cn } from "@/lib/utils"
import type { DiaCalendario } from "@/types"

/** Barra de horas ocupadas contra la capacidad del día. */
export function BarraCarga({ dia, className }: { dia: DiaCalendario; className?: string }) {
  const pct = dia.capacidad > 0 ? Math.min((dia.horas_ocupadas / dia.capacidad) * 100, 100) : 0
  return (
    <span aria-hidden className={cn("block h-1.5 w-full overflow-hidden rounded-full bg-muted", className)}>
      <span
        className={cn("block h-full rounded-full", NIVEL_CARGA[dia.nivel].barra)}
        style={{ width: `${pct}%` }}
      />
    </span>
  )
}
