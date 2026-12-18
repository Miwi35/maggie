import { useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Dialog from '@mui/material/Dialog'
import IconButton from '@mui/material/IconButton'
import Typography from '@mui/material/Typography'
import CloseIcon from '@mui/icons-material/Close'
import type { DraftPhoto } from './useDraftPhotos'

export interface MessagePhoto {
  index: number
  url: string
}

const THUMB = 60

/** The photos about to leave, above the field, each with its cross. */
export function DraftPhotos({ photos, onRemove }: { photos: DraftPhoto[]; onRemove: (id: string) => void }) {
  if (photos.length === 0) return null
  return (
    <Box data-testid="chat-draft-photos" sx={{ display: 'flex', gap: 1, px: '16px', pt: '12px', flexWrap: 'wrap' }}>
      {photos.map((photo, i) => (
        <Box key={photo.id} sx={{ position: 'relative', width: THUMB, height: THUMB }}>
          <Box
            component="img"
            src={photo.previewUrl}
            alt={`Photo jointe ${i + 1}`}
            sx={{ width: THUMB, height: THUMB, objectFit: 'cover', borderRadius: 1.5, display: 'block' }}
          />
          <IconButton
            size="small"
            aria-label={`Retirer la photo ${i + 1}`}
            onClick={() => onRemove(photo.id)}
            sx={{
              position: 'absolute',
              top: -6,
              right: -6,
              width: 20,
              height: 20,
              bgcolor: 'background.paper',
              border: 1,
              borderColor: 'divider',
              '&:hover': { bgcolor: 'background.paper' },
            }}
          >
            <CloseIcon sx={{ fontSize: 12 }} />
          </IconButton>
        </Box>
      ))}
    </Box>
  )
}

type Source = { state: 'loading' } | { state: 'ready'; url: string } | { state: 'gone' }

const isLocal = (url: string) => url.startsWith('blob:')

function BubblePhoto({
  photo,
  authHeaders,
  onOpen,
}: {
  photo: MessagePhoto
  authHeaders: () => Record<string, string>
  onOpen: (url: string) => void
}) {
  const [source, setSource] = useState<Source>(isLocal(photo.url) ? { state: 'ready', url: photo.url } : { state: 'loading' })
  const [retried, setRetried] = useState(false)

  const load = async () => {
    try {
      const res = await fetch(photo.url, { headers: authHeaders() })
      if (!res.ok) return setSource({ state: 'gone' })
      const { url } = (await res.json()) as { url: string }
      setSource({ state: 'ready', url })
    } catch {
      setSource({ state: 'gone' })
    }
  }

  useEffect(() => {
    if (isLocal(photo.url)) return
    void load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [photo.url])

  if (source.state === 'gone') return <PhotoGone />
  if (source.state === 'loading') return <Box sx={{ width: 120, height: 120, borderRadius: 1.5, bgcolor: 'action.hover' }} />
  return (
    <Box
      component="img"
      src={source.url}
      alt={`Photo ${photo.index + 1}`}
      data-testid="chat-photo"
      onClick={(e: React.MouseEvent) => {
        e.stopPropagation()
        onOpen(source.url)
      }}
      onError={() => {
        // A signed address runs out: ask for a fresh one, once.
        if (isLocal(photo.url) || retried) return setSource({ state: 'gone' })
        setRetried(true)
        void load()
      }}
      sx={{ maxWidth: 200, maxHeight: 200, borderRadius: 1.5, display: 'block', cursor: 'zoom-in', objectFit: 'cover' }}
    />
  )
}

const PhotoGone = () => (
  <Typography variant="caption" component="div" sx={{ opacity: 0.8, fontStyle: 'italic' }}>
    Photo non conservée
  </Typography>
)

/** The photos of a message, in its bubble; a click opens one full size. */
export function BubblePhotos({
  photos,
  authHeaders,
}: {
  photos: MessagePhoto[]
  authHeaders: () => Record<string, string>
}) {
  const [opened, setOpened] = useState<string | null>(null)
  if (photos.length === 0) return <PhotoGone />
  return (
    <>
      <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', mb: 0.5 }}>
        {photos.map((photo) => (
          <BubblePhoto key={photo.index} photo={photo} authHeaders={authHeaders} onOpen={setOpened} />
        ))}
      </Box>
      <Dialog open={opened !== null} onClose={() => setOpened(null)} maxWidth="lg" aria-label="Photo en grand">
        {opened && <Box component="img" src={opened} alt="Photo en grand" sx={{ display: 'block', maxWidth: '100%', maxHeight: '90vh' }} />}
      </Dialog>
    </>
  )
}
