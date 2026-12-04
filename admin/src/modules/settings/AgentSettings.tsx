import { useCallback, useEffect, useRef, useState } from 'react'
import { useNotify } from 'react-admin'
import { Link as RouterLink, useSearchParams } from 'react-router-dom'
import Link from '@mui/material/Link'
import { rulePage } from './ruleVersions'
import { AGENT_STREAMS, agentTopic, getStoredUserId } from '../../hooks/agentTopics'
import { mercureUrl } from '../../hooks/mercureUrl'
import { announceAgentName } from '../../hooks/useAgentName'
import { agentFetch } from './agentFetch'
import { StyleProposals } from './StyleProposals'
import { AgentRendezvousCards } from './AgentRendezvousCards'
import { ActivityJournal } from './ActivityJournal'
import { WorkTab } from './WorkTab'
import { MemorySettings, type MemoryNotice } from './MemorySettings'
import { useMercure } from '../../hooks/useMercure'
import { useUserPreferences } from '../../hooks/useUserPreferences'
import { PROACTION_STATUS_LABELS } from '../calendar/proaction'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Card from '@mui/material/Card'
import CardContent from '@mui/material/CardContent'
import Chip from '@mui/material/Chip'
import CircularProgress from '@mui/material/CircularProgress'
import Collapse from '@mui/material/Collapse'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import IconButton from '@mui/material/IconButton'
import MenuItem from '@mui/material/MenuItem'
import Tab from '@mui/material/Tab'
import Tabs from '@mui/material/Tabs'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import AddIcon from '@mui/icons-material/Add'
import DeleteIcon from '@mui/icons-material/Delete'
import EditIcon from '@mui/icons-material/Edit'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import SaveIcon from '@mui/icons-material/Save'

const MERCURE_URL =
  import.meta.env.VITE_MERCURE_PUBLIC_URL || 'http://maggie.local/.well-known/mercure'

interface PersonalityConfig {
  name: string
  language: string
  backstory: string
}

/** A run of Maggie filed in the « Maggie » agenda, as `/api/proactions` serves it (MAG-328). */
interface Proaction {
  id: string
  prompt: string
  executionStatus: string | null
  startAt: string | null
  completedAt: string | null
}

const PROACTION_TOPICS = ['/api/proactions/{id}']
const PROACTION_REFETCH_DELAYS_MS = [1500, 5000]

type InstructionKind = 'planning' | 'behavior' | 'skill'

interface Instruction {
  id: string
  content: string
  kind: InstructionKind
  skill?: string | null
  createdAt: string | null
  updatedAt: string | null
}

/** What each kind is for, in the words of the tab (MAG-22). */
const instructionKinds: Array<{ value: Exclude<InstructionKind, 'skill'>; label: string; placeholder: string }> = [
  {
    value: 'planning',
    label: 'Planification',
    placeholder: 'Ex: Envoie-moi un résumé de ma journée chaque matin à 9h',
  },
  {
    value: 'behavior',
    label: 'Comportement',
    placeholder: 'Ex: Tutoie-moi et évite les emojis',
  },
]

/** Derived, so the chip in the table and the option in the form cannot drift apart. */
const instructionKindLabels = {
  ...(Object.fromEntries(instructionKinds.map((kind) => [kind.value, kind.label])) as Record<
    Exclude<InstructionKind, 'skill'>,
    string
  >),
  skill: 'Compétence',
}

interface SkillSummary {
  name: string
  description: string
  tags: string[]
  shipped?: boolean
}

interface SkillForm {
  name: string
  description: string
  tags: string
  content: string
}

const emptySkillForm: SkillForm = { name: '', description: '', tags: '', content: '' }

const statusColors: Record<string, 'default' | 'warning' | 'success' | 'error' | 'info'> = {
  pending: 'warning',
  running: 'info',
  completed: 'success',
  failed: 'error',
}

async function fetchProactions(): Promise<Proaction[]> {
  const token = localStorage.getItem('token')
  const res = await fetch('/api/proactions?order[startAt]=asc&pagination=false', {
    headers: { Accept: 'application/ld+json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
  })
  if (!res.ok) throw new Error(`proactions ${res.status}`)
  const body = (await res.json()) as { member?: Proaction[] }
  return body.member ?? []
}

function formatDateTime(iso: string | null): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('fr-FR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

const TABS = [
  { key: 'personnalite', label: 'Personnalité' },
  { key: 'travaux', label: 'Travaux' },
  { key: 'journal', label: 'Journal' },
  { key: 'competences', label: 'Compétences' },
  { key: 'consignes', label: 'Consignes' },
  { key: 'proactions', label: 'Proactions' },
  { key: 'memoire', label: 'Mémoire' },
] as const

type TabKey = (typeof TABS)[number]['key']

export const AgentSettings = () => {
  const notify = useNotify()
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [personality, setPersonality] = useState<PersonalityConfig>({
    name: '',
    language: '',
    backstory: '',
  })
  const [proactions, setProactions] = useState<Proaction[]>([])

  // Instructions state
  const [instructions, setInstructions] = useState<Instruction[]>([])
  const [newInstructionContent, setNewInstructionContent] = useState('')
  const [newInstructionKind, setNewInstructionKind] = useState<InstructionKind>('planning')
  const [addingInstruction, setAddingInstruction] = useState(false)

  // Skills state
  const [skills, setSkills] = useState<SkillSummary[]>([])
  const [expandedSkill, setExpandedSkill] = useState<string | null>(null)
  const [skillContent, setSkillContent] = useState<Record<string, string>>({})
  const [skillForm, setSkillForm] = useState<SkillForm>(emptySkillForm)
  const [addingSkill, setAddingSkill] = useState(false)
  const [editDialog, setEditDialog] = useState<SkillForm | null>(null)
  const [savingSkill, setSavingSkill] = useState(false)
  const [searchParams] = useSearchParams()
  const requestedTab = searchParams.get('tab')
  const [tab, setTab] = useState<TabKey>(TABS.some((t) => t.key === requestedTab) ? (requestedTab as TabKey) : 'personnalite')

  useEffect(() => {
    if (TABS.some((t) => t.key === requestedTab)) setTab(requestedTab as TabKey)
  }, [requestedTab])

  const loadProactions = useCallback(async () => {
    try {
      setProactions(await fetchProactions())
    } catch {
      notify('Erreur lors du chargement des proactions', { type: 'error' })
    }
  }, [notify])

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [persRes, , instrRes, skillRes] = await Promise.all([
        agentFetch('/personality'),
        loadProactions(),
        agentFetch('/instructions'),
        agentFetch('/skills'),
      ])
      if (persRes.ok) setPersonality(await persRes.json())
      if (instrRes.ok) setInstructions(await instrRes.json())
      if (skillRes.ok) setSkills(await skillRes.json())
    } catch {
      notify('Erreur lors du chargement des paramètres agent', { type: 'error' })
    } finally {
      setLoading(false)
    }
  }, [notify, loadProactions])

  useEffect(() => {
    loadData()
  }, [loadData])

  // The list is served from the search index, which trails the update: refetch again after it.
  const proactionTimers = useRef<ReturnType<typeof setTimeout>[]>([])
  const onProactionUpdate = useCallback(() => {
    void loadProactions()
    proactionTimers.current.forEach(clearTimeout)
    proactionTimers.current = PROACTION_REFETCH_DELAYS_MS.map((delay) => setTimeout(loadProactions, delay))
  }, [loadProactions])
  useEffect(() => () => proactionTimers.current.forEach(clearTimeout), [])
  useMercure(PROACTION_TOPICS, onProactionUpdate)

  const memoryListeners = useRef(new Set<(paths: MemoryNotice) => void>())
  const subscribeMemory = useCallback((listener: (paths: MemoryNotice) => void) => {
    memoryListeners.current.add(listener)
    return () => {
      memoryListeners.current.delete(listener)
    }
  }, [])

  // The page's own Mercure connection also carries the preferences: a sixth stream would leave the
  // browser no connection for a PATCH over HTTP/1.1 (MAG-473).
  const { preferences, updatePreference, refresh: refreshPreferences } = useUserPreferences()
  const refreshPreferencesRef = useRef(refreshPreferences)
  useEffect(() => {
    refreshPreferencesRef.current = refreshPreferences
  })

  // Mercure subscriptions for live updates
  useEffect(() => {
    const userId = getStoredUserId()
    if (!userId) return

    const url = mercureUrl(MERCURE_URL, [
      agentTopic(AGENT_STREAMS.instructions, userId),
      agentTopic(AGENT_STREAMS.skills, userId),
      agentTopic(AGENT_STREAMS.memory, userId),
      `/users/${userId}/api/user_preferences/{id}`,
    ])
    const eventSource = new EventSource(url.toString(), { withCredentials: true })

    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)

        // Detect type by shape
        if ('theme' in data) {
          // The rendezvous' preferences, changed elsewhere (the phone)
          refreshPreferencesRef.current()
        } else if ('paths' in data) {
          // Memory notice
          memoryListeners.current.forEach((listener) => listener(data.paths ?? null))
        } else if ('tags' in data || (data.deleted && 'name' in data)) {
          // Skill
          if (data.deleted) {
            setSkills((prev) => prev.filter((s) => s.name !== data.name))
          } else {
            setSkills((prev) => {
              const idx = prev.findIndex((s) => s.name === data.name)
              if (idx >= 0) {
                const next = [...prev]
                next[idx] = data
                return next
              }
              return [...prev, data]
            })
          }
        } else if ('content' in data || (data.deleted && 'id' in data)) {
          // Instruction
          if (data.deleted) {
            setInstructions((prev) => prev.filter((i) => i.id !== data.id))
          } else {
            setInstructions((prev) => {
              const idx = prev.findIndex((i) => i.id === data.id)
              if (idx >= 0) {
                const next = [...prev]
                next[idx] = data
                return next
              }
              return [data, ...prev]
            })
          }
        }
      } catch {
        // ignore malformed messages
      }
    }

    return () => eventSource.close()
  }, [])

  // --- Personality handlers ---

  const handleSave = async () => {
    setSaving(true)
    try {
      const res = await agentFetch('/personality', {
        method: 'PUT',
        body: JSON.stringify(personality),
      })
      if (res.ok) {
        const saved = await res.json()
        setPersonality(saved)
        announceAgentName(saved.name)
        notify('Personnalité mise à jour', { type: 'success' })
      } else {
        notify('Erreur lors de la sauvegarde', { type: 'error' })
      }
    } catch {
      notify('Erreur réseau', { type: 'error' })
    } finally {
      setSaving(false)
    }
  }

  // --- Instruction handlers ---

  const handleAddInstruction = async () => {
    if (!newInstructionContent.trim()) return
    setAddingInstruction(true)
    try {
      const res = await agentFetch('/instructions', {
        method: 'POST',
        body: JSON.stringify({ content: newInstructionContent.trim(), kind: newInstructionKind }),
      })
      if (res.ok) {
        const instruction = await res.json()
        setInstructions((prev) => [instruction, ...prev])
        setNewInstructionContent('')
        notify('Instruction ajoutée', { type: 'success' })
      } else {
        notify("Erreur lors de l'ajout", { type: 'error' })
      }
    } catch {
      notify('Erreur réseau', { type: 'error' })
    } finally {
      setAddingInstruction(false)
    }
  }

  const handleDeleteInstruction = async (id: string) => {
    try {
      const res = await agentFetch(`/instructions/${id}`, { method: 'DELETE' })
      if (res.ok) {
        setInstructions((prev) => prev.filter((i) => i.id !== id))
        notify('Instruction supprimée', { type: 'success' })
      } else {
        notify('Erreur lors de la suppression', { type: 'error' })
      }
    } catch {
      notify('Erreur réseau', { type: 'error' })
    }
  }

  // --- Skill handlers ---

  const handleExpandSkill = async (name: string) => {
    if (expandedSkill === name) {
      setExpandedSkill(null)
      return
    }
    setExpandedSkill(name)
    if (!skillContent[name]) {
      try {
        const res = await agentFetch(`/skills/${encodeURIComponent(name)}`)
        if (res.ok) {
          const data = await res.json()
          setSkillContent((prev) => ({ ...prev, [name]: data.content }))
        }
      } catch {
        // ignore
      }
    }
  }

  const handleAddSkill = async () => {
    if (!skillForm.name.trim() || !skillForm.content.trim()) return
    setAddingSkill(true)
    try {
      const tags = skillForm.tags
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean)
      const res = await agentFetch('/skills', {
        method: 'POST',
        body: JSON.stringify({
          name: skillForm.name.trim(),
          description: skillForm.description.trim(),
          tags,
          content: skillForm.content.trim(),
        }),
      })
      if (res.ok) {
        const skill = await res.json()
        setSkills((prev) => [...prev, skill])
        setSkillForm(emptySkillForm)
        notify('Compétence créée', { type: 'success' })
      } else {
        notify('Erreur lors de la création', { type: 'error' })
      }
    } catch {
      notify('Erreur réseau', { type: 'error' })
    } finally {
      setAddingSkill(false)
    }
  }

  const handleEditSkill = async (name: string) => {
    try {
      const res = await agentFetch(`/skills/${encodeURIComponent(name)}`)
      if (res.ok) {
        const data = await res.json()
        let body = data.content || ''
        const parts = body.split('---')
        if (parts.length >= 3) {
          body = parts.slice(2).join('---').trim()
        }
        setEditDialog({
          name: data.name,
          description: data.description || '',
          tags: (data.tags || []).join(', '),
          content: body,
        })
      }
    } catch {
      notify('Erreur réseau', { type: 'error' })
    }
  }

  const handleSaveSkillEdit = async () => {
    if (!editDialog) return
    setSavingSkill(true)
    try {
      const tags = editDialog.tags
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean)
      const res = await agentFetch(`/skills/${encodeURIComponent(editDialog.name)}`, {
        method: 'PUT',
        body: JSON.stringify({
          description: editDialog.description,
          tags,
          content: editDialog.content,
        }),
      })
      if (res.ok) {
        const updated = await res.json()
        setSkills((prev) => prev.map((s) => (s.name === updated.name ? updated : s)))
        setSkillContent((prev) => {
          const next = { ...prev }
          delete next[editDialog.name]
          return next
        })
        setEditDialog(null)
        notify('Compétence mise à jour', { type: 'success' })
      } else {
        notify('Erreur lors de la mise à jour', { type: 'error' })
      }
    } catch {
      notify('Erreur réseau', { type: 'error' })
    } finally {
      setSavingSkill(false)
    }
  }

  const handleDeleteSkill = async (name: string) => {
    try {
      const res = await agentFetch(`/skills/${encodeURIComponent(name)}`, { method: 'DELETE' })
      if (res.ok) {
        setSkills((prev) => prev.filter((s) => s.name !== name))
        notify('Compétence supprimée', { type: 'success' })
      } else {
        notify('Erreur lors de la suppression', { type: 'error' })
      }
    } catch {
      notify('Erreur réseau', { type: 'error' })
    }
  }

  if (loading) {
    return (
      <Box display="flex" justifyContent="center" mt={4}>
        <CircularProgress />
      </Box>
    )
  }

  return (
    <Box maxWidth={tab === 'memoire' ? 1400 : 900} mx="auto" mt={2}>
      <AgentRendezvousCards preferences={preferences} updatePreference={updatePreference} />
      <Card>
        <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ borderBottom: 1, borderColor: 'divider' }}>
          {TABS.map((t) => (
            <Tab key={t.key} value={t.key} label={t.label} />
          ))}
        </Tabs>

        {/* Personality tab */}
        {tab === 'personnalite' && (
          <CardContent>
            <Stack spacing={2}>
              <Stack direction="row" spacing={2}>
                <TextField
                  label="Nom"
                  value={personality.name}
                  onChange={(e) => setPersonality((p) => ({ ...p, name: e.target.value }))}
                  size="small"
                  sx={{ flex: 1 }}
                />
                <TextField
                  label="Langue"
                  value={personality.language}
                  onChange={(e) => setPersonality((p) => ({ ...p, language: e.target.value }))}
                  size="small"
                  sx={{ flex: 1 }}
                />
              </Stack>
              <TextField
                label="Backstory"
                value={personality.backstory}
                onChange={(e) => setPersonality((p) => ({ ...p, backstory: e.target.value }))}
                multiline
                minRows={3}
                maxRows={10}
                fullWidth
              />
              <Box display="flex" justifyContent="flex-end">
                <Button
                  variant="contained"
                  startIcon={saving ? <CircularProgress size={16} /> : <SaveIcon />}
                  onClick={handleSave}
                  disabled={saving}
                >
                  Enregistrer
                </Button>
              </Box>
            </Stack>
          </CardContent>
        )}

        {/* Consignes tab (the Instructions) */}
        {tab === 'consignes' && (
          <CardContent>
            <Typography variant="body2" color="text.secondary" mb={2}>
              Directives de planification (quand Maggie agit d&apos;elle-même) et préférences de
              comportement (comment elle te répond, appliquées à chaque message).
            </Typography>

            <StyleProposals
              onAccepted={(instruction: Instruction) =>
                setInstructions((prev) => [instruction, ...prev.filter((i) => i.id !== instruction.id)])
              }
            />

            {instructions.length > 0 && (
              <TableContainer sx={{ mb: 2 }}>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Contenu</TableCell>
                      <TableCell>Type</TableCell>
                      <TableCell>Créée le</TableCell>
                      <TableCell width={60} />
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {instructions.map((i) => (
                      <TableRow key={i.id}>
                        <TableCell>
                          <Link component={RouterLink} to={rulePage('instruction', i.id)} variant="body2" color="inherit" underline="hover">
                            {i.content}
                          </Link>
                        </TableCell>
                        <TableCell>
                          <Chip
                            size="small"
                            label={
                              i.kind === 'skill' && i.skill
                                ? `Compétence · ${i.skill}`
                                : (instructionKindLabels[i.kind] ?? i.kind)
                            }
                            color={i.kind === 'behavior' ? 'secondary' : 'default'}
                          />
                        </TableCell>
                        <TableCell>
                          <Typography variant="body2">{formatDateTime(i.createdAt)}</Typography>
                        </TableCell>
                        <TableCell>
                          <IconButton size="small" color="error" onClick={() => handleDeleteInstruction(i.id)}>
                            <DeleteIcon fontSize="small" />
                          </IconButton>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}

            <Stack direction="row" spacing={2} alignItems="flex-start">
              <TextField
                select
                label="Type"
                value={newInstructionKind}
                onChange={(e) => setNewInstructionKind(e.target.value as InstructionKind)}
                size="small"
                sx={{ minWidth: 160, mt: '4px !important' }}
              >
                {instructionKinds.map((kind) => (
                  <MenuItem key={kind.value} value={kind.value}>
                    {kind.label}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                label="Nouvelle instruction"
                value={newInstructionContent}
                onChange={(e) => setNewInstructionContent(e.target.value)}
                multiline
                minRows={2}
                maxRows={4}
                fullWidth
                size="small"
                placeholder={
                  instructionKinds.find((kind) => kind.value === newInstructionKind)?.placeholder
                }
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault()
                    handleAddInstruction()
                  }
                }}
              />
              <Button
                variant="contained"
                startIcon={addingInstruction ? <CircularProgress size={16} /> : <AddIcon />}
                onClick={handleAddInstruction}
                disabled={addingInstruction || !newInstructionContent.trim()}
                sx={{ minWidth: 120, mt: '4px !important' }}
              >
                Ajouter
              </Button>
            </Stack>
          </CardContent>
        )}

        {/* Skills tab */}
        {tab === 'competences' && (
          <CardContent>
            <Typography variant="body2" color="text.secondary" mb={2}>
              Procédures qui enseignent à Maggie comment réaliser des tâches spécifiques.
            </Typography>

            {skills.length > 0 && (
              <TableContainer sx={{ mb: 2 }}>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Nom</TableCell>
                      <TableCell>Description</TableCell>
                      <TableCell>Tags</TableCell>
                      <TableCell width={120} />
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {skills.map((s) => (
                      <>
                        <TableRow key={s.name}>
                          <TableCell>
                            {s.shipped ? (
                              <Typography variant="body2" fontWeight="medium">
                                {s.name}
                              </Typography>
                            ) : (
                              <Link
                                component={RouterLink}
                                to={rulePage('skill', s.name)}
                                variant="body2"
                                fontWeight="medium"
                                color="inherit"
                                underline="hover"
                              >
                                {s.name}
                              </Link>
                            )}
                          </TableCell>
                          <TableCell>
                            <Typography variant="body2">{s.description}</Typography>
                          </TableCell>
                          <TableCell>
                            <Stack direction="row" spacing={0.5} flexWrap="wrap" useFlexGap>
                              {s.tags.map((tag) => (
                                <Chip key={tag} label={tag} size="small" variant="outlined" />
                              ))}
                            </Stack>
                          </TableCell>
                          <TableCell>
                            <Stack direction="row" spacing={0.5}>
                              <IconButton
                                size="small"
                                onClick={() => handleExpandSkill(s.name)}
                                sx={{
                                  transform: expandedSkill === s.name ? 'rotate(180deg)' : 'none',
                                  transition: 'transform 0.2s',
                                }}
                              >
                                <ExpandMoreIcon fontSize="small" />
                              </IconButton>
                              <IconButton size="small" onClick={() => handleEditSkill(s.name)}>
                                <EditIcon fontSize="small" />
                              </IconButton>
                              <IconButton
                                size="small"
                                color="error"
                                onClick={() => handleDeleteSkill(s.name)}
                              >
                                <DeleteIcon fontSize="small" />
                              </IconButton>
                            </Stack>
                          </TableCell>
                        </TableRow>
                        <TableRow key={`${s.name}-content`}>
                          <TableCell colSpan={4} sx={{ py: 0, borderBottom: expandedSkill === s.name ? undefined : 'none' }}>
                            <Collapse in={expandedSkill === s.name} timeout="auto" unmountOnExit>
                              <Box sx={{ py: 2 }}>
                                <Typography
                                  variant="body2"
                                  component="pre"
                                  sx={{ whiteSpace: 'pre-wrap', fontFamily: 'monospace', bgcolor: 'grey.50', p: 2, borderRadius: 1 }}
                                >
                                  {skillContent[s.name] || 'Chargement...'}
                                </Typography>
                              </Box>
                            </Collapse>
                          </TableCell>
                        </TableRow>
                      </>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}

            <Typography variant="subtitle2" mb={1}>
              Ajouter une compétence
            </Typography>
            <Stack spacing={2}>
              <Stack direction="row" spacing={2}>
                <TextField
                  label="Nom"
                  value={skillForm.name}
                  onChange={(e) => setSkillForm((f) => ({ ...f, name: e.target.value }))}
                  size="small"
                  sx={{ flex: 1 }}
                  placeholder="concert-event-link"
                />
                <TextField
                  label="Tags (séparés par des virgules)"
                  value={skillForm.tags}
                  onChange={(e) => setSkillForm((f) => ({ ...f, tags: e.target.value }))}
                  size="small"
                  sx={{ flex: 1 }}
                  placeholder="concert, calendrier, lien"
                />
              </Stack>
              <TextField
                label="Description"
                value={skillForm.description}
                onChange={(e) => setSkillForm((f) => ({ ...f, description: e.target.value }))}
                size="small"
                fullWidth
                placeholder="Rechercher et ajouter un lien web lors de l'ajout d'un concert"
              />
              <TextField
                label="Contenu"
                value={skillForm.content}
                onChange={(e) => setSkillForm((f) => ({ ...f, content: e.target.value }))}
                multiline
                minRows={4}
                maxRows={10}
                fullWidth
                size="small"
                placeholder="Procédure détaillée..."
              />
              <Box display="flex" justifyContent="flex-end">
                <Button
                  variant="contained"
                  startIcon={addingSkill ? <CircularProgress size={16} /> : <AddIcon />}
                  onClick={handleAddSkill}
                  disabled={addingSkill || !skillForm.name.trim() || !skillForm.content.trim()}
                >
                  Créer
                </Button>
              </Box>
            </Stack>
          </CardContent>
        )}

        {/* Proactions tab */}
        {tab === 'proactions' && (
          <CardContent>
            {proactions.length === 0 ? (
              <Typography variant="body2" color="text.secondary">
                Aucune proaction pour le moment.
              </Typography>
            ) : (
              <TableContainer>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Prompt</TableCell>
                      <TableCell>Statut</TableCell>
                      <TableCell>Planifiée</TableCell>
                      <TableCell>Terminée</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {proactions.map((p) => (
                      <TableRow key={p.id}>
                        <TableCell sx={{ maxWidth: 350 }}>
                          <Typography variant="body2" noWrap title={p.prompt}>
                            {p.prompt}
                          </Typography>
                        </TableCell>
                        <TableCell>
                          <Chip
                            label={PROACTION_STATUS_LABELS[p.executionStatus ?? ''] ?? 'Inconnue'}
                            color={statusColors[p.executionStatus ?? ''] ?? 'default'}
                            size="small"
                          />
                        </TableCell>
                        <TableCell>
                          <Typography variant="body2">{formatDateTime(p.startAt)}</Typography>
                        </TableCell>
                        <TableCell>
                          <Typography variant="body2">{formatDateTime(p.completedAt)}</Typography>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
          </CardContent>
        )}

        {/* Memory tab */}
        {tab === 'memoire' && (
          <CardContent>
            <MemorySettings notify={notify} subscribe={subscribeMemory} />
          </CardContent>
        )}

        {tab === 'travaux' && (
          <CardContent>
            <WorkTab />
          </CardContent>
        )}

        {/* Journal tab (MAG-688) */}
        {tab === 'journal' && (
          <CardContent>
            <ActivityJournal focusTurn={searchParams.get('turn') ?? undefined} />
          </CardContent>
        )}
      </Card>

      {/* Skill edit dialog */}
      <Dialog open={!!editDialog} onClose={() => setEditDialog(null)} maxWidth="md" fullWidth>
        <DialogTitle>Modifier la compétence</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField
              label="Nom"
              value={editDialog?.name || ''}
              disabled
              size="small"
              fullWidth
            />
            <TextField
              label="Description"
              value={editDialog?.description || ''}
              onChange={(e) => setEditDialog((d) => d ? { ...d, description: e.target.value } : d)}
              size="small"
              fullWidth
            />
            <TextField
              label="Tags (séparés par des virgules)"
              value={editDialog?.tags || ''}
              onChange={(e) => setEditDialog((d) => d ? { ...d, tags: e.target.value } : d)}
              size="small"
              fullWidth
            />
            <TextField
              label="Contenu"
              value={editDialog?.content || ''}
              onChange={(e) => setEditDialog((d) => d ? { ...d, content: e.target.value } : d)}
              multiline
              minRows={6}
              maxRows={15}
              fullWidth
              size="small"
            />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setEditDialog(null)}>Annuler</Button>
          <Button
            variant="contained"
            onClick={handleSaveSkillEdit}
            disabled={savingSkill}
            startIcon={savingSkill ? <CircularProgress size={16} /> : undefined}
          >
            Enregistrer
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
