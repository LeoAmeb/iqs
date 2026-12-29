import type { EstatusPedido } from "@/types"

export const ESTATUS_LABELS: Record<EstatusPedido, string> = {
  pendiente: "Pendiente",
  proximo: "Próximo",
  urgente: "Urgente",
  en_produccion: "En Producción",
  listo: "Listo",
  entregado: "Entregado",
  cancelado: "Cancelado",
}

export const ESTATUS_VARIANT: Record<EstatusPedido, "default" | "secondary" | "destructive" | "outline"> = {
  pendiente: "secondary",
  proximo: "default",
  urgente: "destructive",
  en_produccion: "default",
  listo: "outline",
  entregado: "outline",
  cancelado: "destructive",
}
