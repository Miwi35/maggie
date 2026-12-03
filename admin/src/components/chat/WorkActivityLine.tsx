import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Link from '@mui/material/Link'
import Typography from '@mui/material/Typography'
import { keyframes } from '@mui/material/styles'
import { Link as RouterLink } from 'react-router-dom'
import { stepsLine, type Work } from '../../modules/settings/work'
import { AGENT_SETTINGS_PATH } from '../layout/navigation'

const pulse = keyframes`
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.45; transform: scale(0.8); }
`

interface WorkActivityLineProps {
  work: Work
  onStop: (id: string) => void
}

/** What Maggie is doing in the background, under the answer that opened it (MAG-1091). */
export const WorkActivityLine = ({ work, onStop }: WorkActivityLineProps) => {
  const steps = stepsLine(work)
  return (
    <Box
      data-testid="work-line"
      data-work-id={work.id}
      sx={{
        alignSelf: 'flex-start',
        width: '88%',
        display: 'flex',
        alignItems: 'center',
        gap: 1.25,
        px: 1.5,
        py: 1,
        borderRadius: '14px',
        bgcolor: 'background.default',
        boxShadow: 'inset 0 0 0 1px rgba(166,139,255,0.28)',
      }}
    >
      <Box
        aria-hidden="true"
        sx={{
          width: 8,
          height: 8,
          flexShrink: 0,
          borderRadius: '50%',
          bgcolor: 'primary.main',
          animation: `${pulse} 1.4s ease-in-out infinite`,
          '@media (prefers-reduced-motion: reduce)': { animation: 'none' },
        }}
      />
      <Link
        component={RouterLink}
        to={`${AGENT_SETTINGS_PATH}?tab=travaux`}
        underline="none"
        color="inherit"
        sx={{ minWidth: 0, flex: 1 }}
      >
        <Typography noWrap data-testid="work-line-now" sx={{ fontSize: 13 }}>
          {work.now || work.title}…
        </Typography>
        <Typography noWrap data-testid="work-line-detail" sx={{ fontSize: 12, color: 'text.secondary' }}>
          {work.title}
          {steps ? ` · ${steps}` : ''}
        </Typography>
      </Link>
      <Button
        data-testid="work-line-stop"
        variant="outlined"
        size="small"
        onClick={() => onStop(work.id)}
        sx={{ borderRadius: 999, height: 32, flexShrink: 0 }}
      >
        Arrêter
      </Button>
    </Box>
  )
}
