"use client"

import { useState } from "react"
import Link from "next/link"
import { isSameMonth } from "date-fns"
import { AlertTriangle, CalendarClock, ChevronLeft, ChevronRight, Play } from "lucide-react"

import { BarraCarga } from "@/components/agenda/barra-carga"
import { DialogoReprogramar } from "@/components/agenda/dialogo-reprogramar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { useCalendario } from "@/hooks/use-agenda"
import { useHasPermission } from "@/hooks/use-has-permission"
import {
  NIVEL_CARGA,
  diasDelMes,
  fechaCorta,
  fechaLarga,
  fechaOHoy,
  formatoHora,
  formatoHoras,
  isoLocal,
  moverMes,
  tituloMes,
} from "@/lib/agenda"
import { ESTATUS_LABELS, ESTATUS_VARIANT } from "@/lib/estatus-pedido"
import { PERMISSIONS } from "@/lib/permissions"
import { cn } from "@/lib/utils"
import type { DiaCalendario, EntregaAgenda, NivelCarga } from "@/types"

const DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
const MAX_VISIBLES = 2

const folioTexto = (folio: number) => `#${String(folio).padStart(4, "0")}`

export function CalendarioPedidos({ fechaInicial }: { fechaInicial?: string | null }) {
  const [mes, setMes] = useState(() => fechaOHoy(fechaInicial))
  const [seleccionado, setSeleccionado] = useState(() => isoLocal(fechaOHoy(fechaInicial)))
  const [reprogramar, setReprogramar] = useState<EntregaAgenda | null>(null)

  const dias = diasDelMes(mes)
  const { data, isLoading, isError, refetch } = useCalendario(
    isoLocal(dias[0]),
    isoLocal(dias[dias.length - 1])
  )
  const porFecha = new Map(data?.map((d) => [d.fecha, d]))
  const diaActivo = porFecha.get(seleccionado)
  const hoy = isoLocal(new Date())

  function irAMes(nuevo: Date) {
    setMes(nuevo)
    setSeleccionado(isoLocal(nuevo))
  }

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 space-y-0 pb-3">
          <CardTitle className="text-lg first-letter:uppercase">{tituloMes(mes)}</CardTitle>
          <div className="flex gap-1.5">
            <Button size="sm" variant="outline" onClick={() => irAMes(new Date())}>
              Hoy
            </Button>
            <Button size="sm" variant="outline" aria-label="Mes anterior" onClick={() => irAMes(moverMes(mes, -1))}>
              <ChevronLeft className="h-4 w-4" />
            </Button>
            <Button size="sm" variant="outline" aria-label="Mes siguiente" onClick={() => irAMes(moverMes(mes, 1))}>
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-3 px-2 sm:px-6">
          {isError ? (
            <div className="space-y-3 py-12 text-center text-sm text-muted-foreground">
              <p>No se pudo cargar el calendario.</p>
              <Button size="sm" variant="outline" onClick={() => refetch()}>
                Reintentar
              </Button>
            </div>
          ) : (
            <div className="grid grid-cols-7 gap-1">
              {DIAS.map((d) => (
                <div key={d} className="pb-1 text-center text-xs font-medium text-muted-foreground">
                  {d}
                </div>
              ))}
              {dias.map((fecha) => {
                const iso = isoLocal(fecha)
                return isLoading ? (
                  <Skeleton key={iso} className="h-16 sm:h-28" />
                ) : (
                  <Celda
                    key={iso}
                    iso={iso}
                    dia={porFecha.get(iso)}
                    fueraDeMes={!isSameMonth(fecha, mes)}
                    esHoy={iso === hoy}
                    activo={iso === seleccionado}
                    onClick={() => setSeleccionado(iso)}
                  />
                )
              })}
            </div>
          )}
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
            {(Object.keys(NIVEL_CARGA) as NivelCarga[]).map((n) => (
              <span key={n} className="flex items-center gap-1.5">
                <span className={cn("h-2 w-2 rounded-full", NIVEL_CARGA[n].barra)} />
                {NIVEL_CARGA[n].label}
              </span>
            ))}
          </div>
        </CardContent>
      </Card>

      {diaActivo && <DetalleDia dia={diaActivo} onReprogramar={setReprogramar} />}

      {reprogramar && (
        <DialogoReprogramar
          pedido={{ ...reprogramar, horas: reprogramar.horas_pendientes }}
          onClose={() => setReprogramar(null)}
        />
      )}
    </div>
  )
}

function Celda({
  iso,
  dia,
  fueraDeMes,
  esHoy,
  activo,
  onClick,
}: {
  iso: string
  dia?: DiaCalendario
  fueraDeMes: boolean
  esHoy: boolean
  activo: boolean
  onClick: () => void
}) {
  const entregas = dia?.entregas ?? []
  // La carga se planea de hoy en adelante; en días pasados no significa nada
  const conCarga = !!dia?.laborable && iso >= isoLocal(new Date())
  const etiqueta = [
    fechaLarga(iso),
    `${entregas.length} ${entregas.length === 1 ? "entrega" : "entregas"}`,
    dia && (conCarga || !dia.laborable) && NIVEL_CARGA[dia.nivel].label,
  ]
    .filter(Boolean)
    .join(", ")

  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={etiqueta}
      aria-pressed={activo}
      className={cn(
        "flex h-16 min-w-0 flex-col gap-1 rounded-md border p-1 text-left transition-colors hover:bg-muted/60 sm:h-28 sm:p-1.5",
        dia && !dia.laborable && "bg-muted/40",
        fueraDeMes && "opacity-50",
        activo && "border-primary ring-1 ring-primary"
      )}
    >
      <span className="flex items-center justify-between gap-1">
        <span
          className={cn(
            "flex h-5 min-w-5 items-center justify-center rounded-full text-xs font-medium",
            esHoy && "bg-primary text-primary-foreground"
          )}
        >
          {Number(iso.slice(8))}
        </span>
        {entregas.length > 0 && (
          <span className="rounded-full bg-secondary px-1.5 text-[10px] font-medium sm:hidden">
            {entregas.length}
          </span>
        )}
      </span>
      <span className="hidden min-h-0 flex-1 flex-col gap-0.5 overflow-hidden sm:flex">
        {entregas.slice(0, MAX_VISIBLES).map((e) => (
          <span
            key={e.id}
            className={cn(
              "truncate rounded bg-secondary px-1 text-[11px] leading-4",
              e.estatus === "entregado" && "text-muted-foreground line-through",
              !e.a_tiempo && "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300"
            )}
          >
            {e.hora_entrega && `${formatoHora(e.hora_entrega)} `}
            {e.nombre_cliente || folioTexto(e.folio)}
          </span>
        ))}
        {entregas.length > MAX_VISIBLES && (
          <span className="px-1 text-[11px] leading-4 text-muted-foreground">
            +{entregas.length - MAX_VISIBLES} más
          </span>
        )}
      </span>
      {conCarga && <BarraCarga dia={dia} className="mt-auto" />}
    </button>
  )
}

function DetalleDia({
  dia,
  onReprogramar,
}: {
  dia: DiaCalendario
  onReprogramar: (entrega: EntregaAgenda) => void
}) {
  const puedeEditar = useHasPermission(PERMISSIONS.PEDIDOS.EDIT)
  const pasado = dia.fecha < isoLocal(new Date())

  return (
    <Card className="lg:sticky lg:top-4">
      <CardHeader className="space-y-2 pb-3">
        <CardTitle className="text-base first-letter:uppercase">{fechaLarga(dia.fecha)}</CardTitle>
        {pasado ? null : dia.laborable ? (
          <>
            <BarraCarga dia={dia} />
            <p className="text-xs text-muted-foreground">
              <span className={cn("font-medium", NIVEL_CARGA[dia.nivel].texto)}>{NIVEL_CARGA[dia.nivel].label}</span>
              {" · "}
              {formatoHoras(dia.horas_ocupadas)} de {formatoHoras(dia.capacidad)}
            </p>
          </>
        ) : (
          <p className="text-xs text-muted-foreground">No laborable{dia.motivo && ` · ${dia.motivo}`}</p>
        )}
      </CardHeader>
      <CardContent className="space-y-5">
        <section className="space-y-2">
          <h3 className="text-sm font-semibold">Entregas ({dia.entregas.length})</h3>
          {dia.entregas.length === 0 && <p className="text-sm text-muted-foreground">Sin entregas este día.</p>}
          {dia.entregas.map((e) => (
            <div key={e.id} className="space-y-1.5 rounded-md border p-2.5 text-sm">
              <div className="flex items-start justify-between gap-2">
                <Link href={`/pedidos/${e.id}`} className="min-w-0 hover:underline">
                  <span className="font-mono text-xs font-bold">{folioTexto(e.folio)}</span>{" "}
                  <span className="font-medium">{e.nombre_cliente}</span>
                </Link>
                <Badge variant={ESTATUS_VARIANT[e.estatus]}>{ESTATUS_LABELS[e.estatus]}</Badge>
              </div>
              <p className="text-xs text-muted-foreground">
                {e.hora_entrega ? formatoHora(e.hora_entrega) : "Sin hora"}
                {e.horas_pendientes > 0 && ` · faltan ${formatoHoras(e.horas_pendientes)}`}
                {e.inicio && ` · trabajar desde ${fechaCorta(e.inicio)}`}
              </p>
              {e.sin_horas && (
                <p className="text-xs text-amber-700 dark:text-amber-400">Tiene productos sin horas capturadas</p>
              )}
              {!e.a_tiempo && (
                <p className="flex items-center gap-1 text-xs font-medium text-red-700 dark:text-red-400">
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0" /> No alcanza el tiempo para esta entrega
                </p>
              )}
              {puedeEditar && e.estatus !== "entregado" && (
                <Button size="sm" variant="outline" className="h-7 text-xs" onClick={() => onReprogramar(e)}>
                  <CalendarClock className="mr-1 h-3.5 w-3.5" /> Reprogramar
                </Button>
              )}
            </div>
          ))}
        </section>

        {dia.trabajos.length > 0 && (
          <section className="space-y-2">
            <h3 className="text-sm font-semibold">Trabajo del día</h3>
            <ul className="space-y-1.5">
              {dia.trabajos.map((t) => (
                <li key={t.pedido_id} className="flex items-start justify-between gap-2 text-sm">
                  <Link href={`/pedidos/${t.pedido_id}`} className="min-w-0 hover:underline">
                    <span className="font-mono text-xs font-bold">{folioTexto(t.folio)}</span> {t.nombre_cliente}
                    <span className="block text-xs text-muted-foreground">
                      {t.es_inicio && (
                        <span className="mr-1 inline-flex items-center gap-0.5 font-medium text-foreground">
                          <Play className="h-3 w-3" /> Empezar ·
                        </span>
                      )}
                      entrega {fechaCorta(t.fecha_entrega)}
                    </span>
                  </Link>
                  <span className="shrink-0 font-medium">{formatoHoras(t.horas)}</span>
                </li>
              ))}
            </ul>
          </section>
        )}
      </CardContent>
    </Card>
  )
}
