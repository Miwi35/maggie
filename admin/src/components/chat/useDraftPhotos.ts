import { useCallback, useEffect, useRef, useState } from 'react'
import { encodePhoto } from './photoEncoder'
import type { ChatPhoto } from './photoEncoder'

export const MAX_PHOTOS = 5
export const TOO_MANY_PHOTOS = '5 photos au maximum.'
export const UNREADABLE_PHOTO = "Cette image n'a pas pu être ouverte."

export interface DraftPhoto extends ChatPhoto {
  id: string
}

let counter = 0

export function useDraftPhotos() {
  const [photos, setPhotos] = useState<DraftPhoto[]>([])
  const [error, setError] = useState<string | null>(null)
  // Slots taken, those still being encoded included: two quick drops must not both fit.
  const taken = useRef(0)
  const live = useRef<DraftPhoto[]>([])
  live.current = photos

  useEffect(
    () => () => {
      live.current.forEach((p) => URL.revokeObjectURL(p.previewUrl))
    },
    [],
  )

  const add = useCallback(async (files: Iterable<File>) => {
    const list = Array.from(files)
    if (list.length === 0) return
    setError(null)
    const room = Math.max(0, MAX_PHOTOS - taken.current)
    const accepted = list.slice(0, room)
    let message: string | null = list.length > room ? TOO_MANY_PHOTOS : null
    taken.current += accepted.length

    const encoded = await Promise.all(
      accepted.map(async (file) => {
        if (!file.type.startsWith('image/')) return null
        try {
          return await encodePhoto(file)
        } catch {
          return null
        }
      }),
    )
    const fresh: DraftPhoto[] = []
    encoded.forEach((photo) => {
      if (photo) fresh.push({ ...photo, id: `photo-${++counter}` })
      else {
        taken.current -= 1
        message = UNREADABLE_PHOTO
      }
    })
    setPhotos((prev) => [...prev, ...fresh])
    setError(message)
  }, [])

  const remove = useCallback((id: string) => {
    const gone = live.current.find((p) => p.id === id)
    if (!gone) return
    URL.revokeObjectURL(gone.previewUrl)
    taken.current -= 1
    setPhotos((prev) => prev.filter((p) => p.id !== id))
    setError(null)
  }, [])

  // The photos leave with the message, whose bubble keeps showing their local address: not released here.
  const clear = useCallback(() => {
    taken.current = 0
    setPhotos([])
    setError(null)
  }, [])

  const restore = useCallback((back: ChatPhoto[]) => {
    const restored = back.map((p) => ({ ...p, id: `photo-${++counter}` }))
    taken.current = restored.length
    setPhotos(restored)
    setError(null)
  }, [])

  return { photos, add, remove, clear, restore, error }
}
