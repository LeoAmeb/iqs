"use client"

import { AlertTriangle, CheckCircle2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { useDisponibilidad } from "@/hooks/use-agenda"
import { useHasPermission } from "@/hooks/use-has-permission"
import { fechaLarga, formatoHoras } from "@/lib/agenda"
import { PERMISSIONS } from "@/lib/permissions"
import { cn } from "@/lib/utils"
import type { Disponibilidad } from "@/types"

interface Props {
  fecha?: string | null
  horas: number
  /** Hay productos sin horas capturadas, así que el cálculo es parcial */
  faltanHoras?: boolean
  listoDiaAntes: boolean
  excluirPedido?: number
  onUsarFecha?: (fecha: string) => void
}

function mensaje(d: Disponibilidad, horas: number): string {
  if (d.pasada) return "Esa fecha ya pasó."
  if (!d.laborable) return `Ese día no se trabaja${d.motivo ? ` (${d.motivo})` : ""}.`
  if (!d.cabe) {
    return horas > 0
      ? `Agenda saturada: necesitas ${formatoHoras(horas)} y solo quedan ${formatoHoras(d.horas_disponibles)} libres para esa entrega.`
      : `Ese día está saturado: ${formatoHoras(d.horas_ocupadas)} ocupadas de ${formatoHoras(d.capacidad)}.`
  }
  return horas > 0
    ? `Hay espacio: quedan ${formatoHoras(d.horas_disponibles)} libres para esa entrega.`
    : `Ese día tiene ${formatoHoras(d.horas_ocupadas)} ocupadas de ${formatoHoras(d.capacidad)}.`
}

/** Avisa si una entrega cabe en la agenda. Solo informa: nunca impide guardar. */
export function AvisoDisponibilidad({
  fecha,
  horas,
  faltanHoras = false,
  listoDiaAntes,
  excluirPedido,
  onUsarFecha,
}: Props) {
  const puedeCotizar = useHasPermission(PERMISSIONS.COTIZACIONES.CREATE)
  const puedeEditar = useHasPermission(PERMISSIONS.PEDIDOS.EDIT)
  const permitido = puedeCotizar || puedeEditar
  const { data, isError, isPlaceholderData } = useDisponibilidad(
    { fecha, horas, listo_dia_antes: listoDiaAntes, excluir_pedido: excluirPedido },
    permitido
  )

  if (!fecha || !permitido) return null
  if (isError) {
    return <p className="text-xs text-muted-foreground">No se pudo revisar la agenda para esa fecha.</p>
  }
  if (!data) return <p className="text-xs text-muted-foreground">Revisando agenda…</p>

  const bien = data.cabe && data.laborable
  const Icono = bien ? CheckCircle2 : AlertTriangle

  return (
    <div
      role="status"
      className={cn(
        "flex gap-2 rounded-lg border px-3 py-2 text-sm transition-opacity",
        bien
          ? "border-green-200 bg-green-50 text-green-800 dark:border-green-800 dark:bg-green-950 dark:text-green-300"
          : "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-300",
        isPlaceholderData && "opacity-60"
      )}
    >
      <Icono className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="min-w-0 space-y-1">
        <p className="font-medium">{mensaje(data, horas)}</p>
        {data.entregas > 0 && (
          <p className="text-xs">
            {data.entregas === 1 ? "Ya hay 1 entrega" : `Ya hay ${data.entregas} entregas`} ese día.
          </p>
        )}
        {bien && data.inicio_sugerido && (
          <p className="text-xs">Empieza a más tardar el {fechaLarga(data.inicio_sugerido)}.</p>
        )}
        {data.siguiente_fecha &&
          (onUsarFecha ? (
            <Button
              type="button"
              size="sm"
              variant="outline"
              className="h-auto whitespace-normal py-1 text-left text-xs text-foreground"
              onClick={() => onUsarFecha(data.siguiente_fecha!)}
            >
              Usar {fechaLarga(data.siguiente_fecha)}
            </Button>
          ) : (
            <p className="text-xs">Siguiente fecha con espacio: {fechaLarga(data.siguiente_fecha)}.</p>
          ))}
        {faltanHoras && (
          <p className="text-xs">Hay productos sin horas: captúralas para un cálculo exacto.</p>
        )}
        {data.pedidos_sin_horas > 0 && (
          <p className="text-xs">
            {data.pedidos_sin_horas === 1
              ? "1 pedido activo no tiene"
              : `${data.pedidos_sin_horas} pedidos activos no tienen`}{" "}
            horas capturadas; la carga real puede ser mayor.
          </p>
        )}
      </div>
    </div>
  )
}
