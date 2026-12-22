import { Activity, ArrowLeft, RefreshCw } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router'
import { webClient } from '@/api/client'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

interface PayloadEntry {
  timestamp: string
  payload: Record<string, unknown>
}

interface PayloadResponse {
  entries: PayloadEntry[]
}

export default function AetramXtsPayloads() {
  const [entries, setEntries] = useState<PayloadEntry[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [error, setError] = useState('')

  const fetchEntries = useCallback(async () => {
    try {
      const response = await webClient.get<PayloadResponse>(
        '/logs/api/aetram-xts-payloads?limit=200',
        { headers: { 'X-Requested-With': 'XMLHttpRequest' } }
      )
      setEntries(Array.isArray(response.data.entries) ? response.data.entries : [])
      setError('')
    } catch {
      setError('Unable to load Aetram XTS payload logs.')
    } finally {
      setIsLoading(false)
      setIsRefreshing(false)
    }
  }, [])

  useEffect(() => {
    void fetchEntries()
    const interval = window.setInterval(() => void fetchEntries(), 3000)
    return () => window.clearInterval(interval)
  }, [fetchEntries])

  const handleRefresh = () => {
    setIsRefreshing(true)
    void fetchEntries()
  }

  return (
    <div className="py-6 space-y-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-2">
            <Link to="/logs" className="text-muted-foreground hover:text-foreground">
              <ArrowLeft className="h-4 w-4" />
            </Link>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <Activity className="h-6 w-6" />
              Aetram XTS Payloads
            </h1>
          </div>
          <p className="text-muted-foreground">
            Final normalized request bodies logged immediately before the XTS POST. Refreshes every
            3 seconds.
          </p>
        </div>
        <Button variant="outline" onClick={handleRefresh} disabled={isRefreshing}>
          <RefreshCw className={`h-4 w-4 mr-2 ${isRefreshing ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
      </div>

      {error && (
        <Card>
          <CardContent className="py-4 text-sm text-destructive">{error}</CardContent>
        </Card>
      )}

      {isLoading ? (
        <div className="flex justify-center py-16">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary" />
        </div>
      ) : entries.length === 0 ? (
        <Card>
          <CardContent className="py-10 text-center text-muted-foreground">
            No XTS payloads logged yet. Entries appear when an order request reaches the XTS
            submission step; viewing this page does not submit an order.
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {[...entries].reverse().map((entry, index) => (
            <Card key={`${entry.timestamp}-${index}`}>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
                <CardTitle className="text-sm font-medium">
                  {new Date(entry.timestamp).toLocaleString()}
                </CardTitle>
                <Badge variant="secondary">XTS POST /orders</Badge>
              </CardHeader>
              <CardContent>
                <pre className="overflow-x-auto rounded-md bg-muted p-3 text-xs leading-relaxed">
                  {JSON.stringify(entry.payload, null, 2)}
                </pre>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
