"use client"

import { useRef } from "react"
import { RotateCcw, Upload } from "lucide-react"
import { useForm } from "react-hook-form"

import { AreaTexto } from "@/components/area-texto"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Separator } from "@/components/ui/separator"
import { Skeleton } from "@/components/ui/skeleton"
import {
  useConfiguracionCotizacion,
  useLogoCotizacion,
  useRestablecerLogo,
  useSubirLogo,
  useUpdateConfiguracionCotizacion,
} from "@/hooks/use-documento-cotizacion"
import type { ConfiguracionCotizacion } from "@/types"

const CAMPOS = [
  { id: "nombre", label: "Nombre del negocio", max: 120, tipo: "text", requerido: true },
  { id: "telefono", label: "Teléfono", max: 50, tipo: "tel", requerido: false },
  { id: "email", label: "Correo", max: 254, tipo: "email", requerido: false },
  { id: "direccion", label: "Dirección", max: 255, tipo: "text", requerido: false },
  { id: "redes", label: "Redes o sitio web", max: 255, tipo: "text", requerido: false },
] as const

export function DocumentoCotizacion() {
  const { data, isLoading } = useConfiguracionCotizacion()
  // El logo solo lo puede leer un administrador: si falla, esta sección no aplica
  const { data: logo, isLoading: cargandoLogo, isError: sinAcceso } = useLogoCotizacion()
  const actualizar = useUpdateConfiguracionCotizacion()
  const { register, handleSubmit } = useForm<ConfiguracionCotizacion>({ values: data })

  if (isLoading || cargandoLogo) return <Skeleton className="h-64 w-full" />
  if (!data || !logo || sinAcceso) return null

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Documento de cotización</CardTitle>
        <p className="text-sm text-muted-foreground">Datos que verá el cliente en el PDF.</p>
      </CardHeader>
      <CardContent className="space-y-5">
        <Logo {...logo} />
        <Separator />
        <form onSubmit={handleSubmit((d) => actualizar.mutate(d))} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            {CAMPOS.map(({ id, label, max, tipo, requerido }) => (
              <div key={id} className="space-y-2">
                <Label htmlFor={`documento-${id}`}>{label}</Label>
                <Input id={`documento-${id}`} type={tipo} maxLength={max} required={requerido} {...register(id)} />
              </div>
            ))}
            <div className="space-y-2">
              <Label htmlFor="documento-dias">Días de validez</Label>
              <Input
                id="documento-dias"
                type="number"
                min={1}
                max={365}
                required
                {...register("dias_validez", { valueAsNumber: true })}
              />
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="documento-condiciones">Condiciones</Label>
              <AreaTexto
                id="documento-condiciones"
                placeholder="Ej. Se requiere 50% de anticipo para iniciar."
                {...register("condiciones")}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="documento-pago">Datos de pago</Label>
              <AreaTexto
                id="documento-pago"
                placeholder="Banco, titular y cuenta para transferir"
                {...register("datos_pago")}
              />
            </div>
          </div>
          <Button type="submit" disabled={actualizar.isPending}>
            {actualizar.isPending ? "Guardando..." : "Guardar documento"}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}

function Logo({ logo, personalizado }: { logo: string; personalizado: boolean }) {
  const entrada = useRef<HTMLInputElement>(null)
  const subir = useSubirLogo()
  const restablecer = useRestablecerLogo()

  return (
    <div className="flex flex-wrap items-center gap-4">
      <div className="flex h-20 w-40 items-center justify-center rounded-md border bg-white p-2">
        {/* eslint-disable-next-line @next/next/no-img-element -- es una data URL, no hay qué optimizar */}
        <img src={logo} alt="Logo del negocio" className="max-h-full max-w-full object-contain" />
      </div>
      <div className="space-y-2">
        <div className="flex gap-2">
          <input
            ref={entrada}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            aria-label="Archivo del logo"
            className="hidden"
            onChange={(e) => {
              const archivo = e.target.files?.[0]
              if (archivo) subir.mutate(archivo)
              e.target.value = "" // permite volver a elegir el mismo archivo
            }}
          />
          <Button size="sm" variant="outline" disabled={subir.isPending} onClick={() => entrada.current?.click()}>
            <Upload className="h-4 w-4 mr-1.5" />
            {subir.isPending ? "Subiendo..." : "Cambiar logo"}
          </Button>
          {personalizado && (
            <Button size="sm" variant="ghost" disabled={restablecer.isPending} onClick={() => restablecer.mutate()}>
              <RotateCcw className="h-4 w-4 mr-1.5" /> Restablecer
            </Button>
          )}
        </div>
        <p className="text-xs text-muted-foreground">PNG, JPG o WebP, hasta 5 MB.</p>
      </div>
    </div>
  )
}
