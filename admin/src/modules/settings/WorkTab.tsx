import { useCallback, useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { subscribeAgentFeed } from '../../hooks/agentFeed'
import { getStoredUserId } from '../../hooks/agentTopics'
import { agentFetch } from './agentFetch'
import { formatOpenedDate, formatWorkDate, isActive, isWork, stepsLine, stopWork, type Work } from './work'

async function loadWorks(status: 'active' | 'finished'): Promise<Work[]> {
  try {
    const res = await agentFetch(`/work?status=${status}`)
    if (!res.ok) return []
    const data: unknown = await res.json()
    return Array.isArray(data) ? data.filter(isWork) : []
  } catch {
    return []
  }
}

function upsertWork(list: Work[], work: Work): Work[] {
  return list.some((w) => w.id === work.id) ? list.map((w) => (w.id === work.id ? work : w)) : [...list, work]
}

function subLine(work: Work): string | null {
  if (work.status === 'waiting') return `ouvert le ${formatOpenedDate(work.createdAt)}`
  const steps = stepsLine(work)
  if (!steps) return work.now ? work.now : null
  return work.now ? `${steps} · ${work.now.charAt(0).toLowerCase()}${work.now.slice(1)}` : steps
}

/** Réglages › Maggie › Travaux: what Maggie runs in the background, and what she finished (MAG-1091). */
export function WorkTab() {
  const [active, setActive] = useState<Work[]>([])
  const [finished, setFinished] = useState<Work[]>([])

  useEffect(() => {
    let cancelled = false
    void Promise.all([loadWorks('active'), loadWorks('finished')]).then(([a, f]) => {
      if (cancelled) return
      setActive(a)
      setFinished(f)
    })
    return () => {
      cancelled = true
    }
  }, [])

  const receive = useCallback((work: Work) => {
    if (isActive(work)) {
      setActive((prev) => upsertWork(prev, work))
      return
    }
    setActive((prev) => prev.filter((w) => w.id !== work.id))
    setFinished((prev) => [work, ...prev.filter((w) => w.id !== work.id)])
  }, [])

  useEffect(() => {
    const userId = getStoredUserId()
    if (!userId) return
    return subscribeAgentFeed(userId, (raw) => {
      try {
        const data: unknown = JSON.parse(raw)
        if (isWork(data)) receive(data)
      } catch {
        // Ignore malformed messages
      }
    })
  }, [receive])

  const stop = async (work: Work) => {
    if (!(await stopWork(work.id))) return
    receive({ ...work, status: 'stopped', finishedAt: new Date().toISOString() })
  }

  return (
    <Box>
      <Typography variant="subtitle1" sx={{ mb: 1 }}>
        En cours
      </Typography>
      {active.length === 0 ? (
        <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
          Aucun travail en cours.
        </Typography>
      ) : (
        <TableContainer sx={{ mb: 3 }}>
          <Table size="small" sx={{ tableLayout: 'fixed' }} data-testid="work-active">
            <TableHead>
              <TableRow>
                <TableCell width="26%">Travail</TableCell>
                <TableCell width="12%">État</TableCell>
                <TableCell>En attente de</TableCell>
                <TableCell width="16%">Prochaine vérification</TableCell>
                <TableCell width="10%" />
              </TableRow>
            </TableHead>
            <TableBody>
              {active.map((w) => (
                <TableRow key={w.id} data-testid="work-row">
                  <TableCell>
                    <Typography variant="body2">{w.title}</Typography>
                    {subLine(w) && (
                      <Typography variant="caption" color="text.secondary">
                        {subLine(w)}
                      </Typography>
                    )}
                  </TableCell>
                  <TableCell>
                    <Chip
                      size="small"
                      label={w.status === 'waiting' ? 'En attente' : 'En cours'}
                      color={w.status === 'waiting' ? 'warning' : 'primary'}
                      variant="outlined"
                    />
                  </TableCell>
                  <TableCell>{w.waitingFor || '—'}</TableCell>
                  <TableCell>{formatWorkDate(w.nextCheck)}</TableCell>
                  <TableCell>
                    <Button size="small" variant="outlined" onClick={() => void stop(w)}>
                      Arrêter
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}

      <Typography variant="subtitle1" sx={{ mb: 1 }}>
        Terminés
      </Typography>
      {finished.length === 0 ? (
        <Typography variant="body2" color="text.secondary">
          Aucun travail terminé.
        </Typography>
      ) : (
        <TableContainer>
          <Table size="small" sx={{ tableLayout: 'fixed' }} data-testid="work-finished">
            <TableHead>
              <TableRow>
                <TableCell width="26%">Travail</TableCell>
                <TableCell width="14%">Fini le</TableCell>
                <TableCell>Rapport</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {finished.map((w) => (
                <TableRow key={w.id} data-testid="work-finished-row">
                  <TableCell>{w.title}</TableCell>
                  <TableCell>{formatWorkDate(w.finishedAt)}</TableCell>
                  <TableCell>
                    {w.report}
                    {w.question && (
                      <>
                        {w.report ? ' ' : ''}
                        <Box component="span" sx={{ color: 'warning.main' }}>
                          Une question vous attend
                        </Box>
                        {` : ${w.question}`}
                      </>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
    </Box>
  )
}
