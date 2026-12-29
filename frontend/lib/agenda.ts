import {
  addMonths,
  eachDayOfInterval,
  endOfMonth,
  endOfWeek,
  format,
  isValid,
  parseISO,
  startOfMonth,
  startOfWeek,
} from "date-fns"
import { es } from "date-fns/locale"
import type { NivelCarga } from "@/types"

/** Texto + color por nivel: el color nunca es la única señal. */
export const NIVEL_CARGA: Record<NivelCarga, { label: string; barra: string; texto: string }> = {
  disponible: { label: "Disponible", barra: "bg-green-500", texto: "text-green-700 dark:text-green-400" },
  casi_lleno: { label: "Casi lleno", barra: "bg-amber-500", texto: "text-amber-700 dark:text-amber-400" },
  saturado: { label: "Saturado", barra: "bg-red-500", texto: "text-red-700 dark:text-red-400" },
  no_laborable: { label: "No laborable", barra: "bg-muted-foreground/30", texto: "text-muted-foreground" },
}

/** Fecha local en ISO. No usar toISOString(): convierte a UTC y de noche adelanta un día. */
export function isoLocal(fecha: Date): string {
  return format(fecha, "yyyy-MM-dd")
}

export function fechaCorta(iso: string): string {
  return format(parseISO(iso), "EEE d MMM", { locale: es })
}

export function fechaLarga(iso: string): string {
  return format(parseISO(iso), "EEEE d 'de' MMMM", { locale: es })
}

export function tituloMes(mes: Date): string {
  return format(mes, "MMMM yyyy", { locale: es })
}

/** "16:30:00" → "16:30" */
export function formatoHora(hora: string): string {
  return hora.slice(0, 5)
}

export function formatoHoras(horas: number): string {
  // Espacio duro: evita que "8 h" se parta en dos líneas
  return `${Math.round(horas * 100) / 100}\u00a0h`
}

/** Interpreta un campo de horas: vacío o inválido es "sin capturar" (null). */
export function aHoras(texto: string): number | null {
  if (texto.trim() === "") return null
  const horas = Number(texto)
  return Number.isFinite(horas) && horas >= 0 ? Math.round(horas * 100) / 100 : null
}

export function sumarHoras(items: { horas_trabajo: number | string | null }[]): number {
  return Math.round(items.reduce((s, i) => s + Number(i.horas_trabajo ?? 0), 0) * 100) / 100
}

/** Semanas completas (lunes a domingo) que cubren el mes. */
export function diasDelMes(mes: Date): Date[] {
  return eachDayOfInterval({
    start: startOfWeek(startOfMonth(mes), { weekStartsOn: 1 }),
    end: endOfWeek(endOfMonth(mes), { weekStartsOn: 1 }),
  })
}

export function moverMes(mes: Date, cantidad: number): Date {
  return addMonths(startOfMonth(mes), cantidad)
}

/** Valida una fecha recibida por URL; si no sirve, regresa hoy. */
export function fechaOHoy(iso: string | null | undefined): Date {
  const fecha = iso ? parseISO(iso) : null
  return fecha && isValid(fecha) ? fecha : new Date()
}
