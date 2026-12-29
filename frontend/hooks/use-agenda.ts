import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import axios from "axios"
import { toast } from "sonner"
import api from "@/lib/api"
import { API_ROUTES } from "@/lib/api-routes"
import type { CapacidadSemanal, DiaCalendario, DiaNoLaborable, Disponibilidad } from "@/types"

export function useCalendario(desde: string, hasta: string, enabled = true) {
  return useQuery({
    queryKey: ["agenda", "calendario", desde, hasta],
    queryFn: async () => {
      const { data } = await api.get<DiaCalendario[]>(API_ROUTES.agenda.calendario, {
        params: { desde, hasta },
      })
      return data
    },
    enabled,
  })
}

interface DisponibilidadParams {
  fecha?: string | null
  horas: number
  listo_dia_antes: boolean
  excluir_pedido?: number
}

export function useDisponibilidad({ fecha, ...params }: DisponibilidadParams, enabled = true) {
  return useQuery({
    queryKey: ["agenda", "disponibilidad", fecha, params],
    queryFn: async () => {
      const { data } = await api.get<Disponibilidad>(API_ROUTES.agenda.disponibilidad, {
        params: { fecha, ...params },
      })
      return data
    },
    enabled: enabled && !!fecha,
    placeholderData: keepPreviousData,
    // Otra persona pudo agendar mientras tanto
    staleTime: 0,
    retry: false,
  })
}

export function useCapacidadSemanal() {
  return useQuery({
    queryKey: ["agenda", "capacidad"],
    queryFn: async () => {
      const { data } = await api.get<CapacidadSemanal>(API_ROUTES.agenda.capacidad)
      return data
    },
  })
}

export function useUpdateCapacidadSemanal() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (payload: Partial<CapacidadSemanal>) =>
      api.patch<CapacidadSemanal>(API_ROUTES.agenda.capacidad, payload).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["agenda"] })
      toast.success("Capacidad actualizada")
    },
    onError: () => toast.error("Error al guardar la capacidad"),
  })
}

export function useDiasNoLaborables(desde: string) {
  return useQuery({
    queryKey: ["agenda", "dias-no-laborables", desde],
    queryFn: async () => {
      const { data } = await api.get<DiaNoLaborable[]>(API_ROUTES.agenda.diasNoLaborables.list, {
        params: { desde },
      })
      return data
    },
  })
}

export function useCrearDiasNoLaborables() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (payload: { fecha: string; hasta?: string; motivo: string }) =>
      api.post<DiaNoLaborable[]>(API_ROUTES.agenda.diasNoLaborables.list, payload).then((r) => r.data),
    onSuccess: (dias) => {
      qc.invalidateQueries({ queryKey: ["agenda"] })
      toast.success(dias.length === 1 ? "Día agregado" : `${dias.length} días agregados`)
    },
    onError: (error) => {
      const errores = axios.isAxiosError(error) ? error.response?.data?.errors : undefined
      const detalle = errores ? Object.values(errores as Record<string, string[]>).flat().join(" ") : ""
      toast.error(detalle || "Error al agregar los días")
    },
  })
}

export function useDeleteDiaNoLaborable() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => api.delete(API_ROUTES.agenda.diasNoLaborables.detail(id)),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["agenda"] })
      toast.success("Día eliminado")
    },
    onError: () => toast.error("Error al eliminar el día"),
  })
}
