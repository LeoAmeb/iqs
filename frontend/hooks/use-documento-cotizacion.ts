import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import axios from "axios"
import { toast } from "sonner"
import api from "@/lib/api"
import { API_ROUTES } from "@/lib/api-routes"
import type { ConfiguracionCotizacion } from "@/types"

interface LogoCotizacion {
  /** data URL */
  logo: string
  /** false = se usa el logo predeterminado */
  personalizado: boolean
}

const CLAVE = ["configuracion-cotizacion"]
const CLAVE_LOGO = ["configuracion-cotizacion-logo"]

function detalleError(error: unknown, respaldo: string): string {
  const errores = axios.isAxiosError(error) ? error.response?.data?.errors : undefined
  return errores ? Object.values(errores as Record<string, string[]>).flat().join(" ") : respaldo
}

export function useConfiguracionCotizacion() {
  return useQuery({
    queryKey: CLAVE,
    queryFn: async () => {
      const { data } = await api.get<ConfiguracionCotizacion>(API_ROUTES.cotizaciones.configuracion)
      return data
    },
  })
}

export function useUpdateConfiguracionCotizacion() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (payload: ConfiguracionCotizacion) =>
      api
        .patch<ConfiguracionCotizacion>(API_ROUTES.cotizaciones.configuracion, payload)
        .then((r) => r.data),
    onSuccess: (data) => {
      qc.setQueryData(CLAVE, data)
      toast.success("Documento actualizado")
    },
    onError: (error) => toast.error(detalleError(error, "Error al guardar los datos del documento")),
  })
}

/** Solo administradores: el servidor responde 403 a los demás. */
export function useLogoCotizacion() {
  return useQuery({
    queryKey: CLAVE_LOGO,
    queryFn: async () => {
      const { data } = await api.get<LogoCotizacion>(API_ROUTES.cotizaciones.logo)
      return data
    },
  })
}

export function useSubirLogo() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (archivo: File) => {
      const cuerpo = new FormData()
      cuerpo.append("logo", archivo)
      return api
        .put<LogoCotizacion>(API_ROUTES.cotizaciones.logo, cuerpo, {
          headers: { "Content-Type": "multipart/form-data" },
        })
        .then((r) => r.data)
    },
    onSuccess: (data) => {
      qc.setQueryData(CLAVE_LOGO, data)
      toast.success("Logo actualizado")
    },
    onError: (error) => toast.error(detalleError(error, "Error al subir el logo")),
  })
}

export function useRestablecerLogo() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api.delete<LogoCotizacion>(API_ROUTES.cotizaciones.logo).then((r) => r.data),
    onSuccess: (data) => {
      qc.setQueryData(CLAVE_LOGO, data)
      toast.success("Logo predeterminado restablecido")
    },
    onError: () => toast.error("Error al restablecer el logo"),
  })
}

export function usePdfCotizacion(id: number, folio: string) {
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.get<Blob>(API_ROUTES.cotizaciones.pdf(id), { responseType: "blob" })
      return new File([data], `Cotizacion-${folio}.pdf`, { type: "application/pdf" })
    },
    onError: () => toast.error("Error al generar el documento"),
  })
}
