import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'

/** Under the owner's bubble: the message was taken into the turn Maggie was answering (MAG-1087). */
export function JoinedTag() {
  return (
    <Box
      data-testid="chat-joined"
      sx={{ alignSelf: 'flex-end', display: 'flex', alignItems: 'center', gap: '4px', px: 1, color: 'text.secondary' }}
    >
      <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" aria-hidden="true">
        <path d="M5 12.5l4.5 4.5L19 7.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <Typography component="span" sx={{ fontSize: 12, color: 'inherit' }}>
        Pris en compte
      </Typography>
    </Box>
  )
}
