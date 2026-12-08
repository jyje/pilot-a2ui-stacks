import * as React from "react"
import { createRoot } from "react-dom/client"
import { useChat } from "@ai-sdk/react"
import { DefaultChatTransport } from "ai"
import {
  ArrowUpIcon, CloudSunIcon, GlobeIcon, MapIcon, MessageCircleDashedIcon,
  ListChecksIcon, PlusIcon, RotateCwIcon, SquareIcon, TableIcon,
} from "lucide-react"
import { motion, useReducedMotion } from "motion/react"
import { Streamdown } from "streamdown"

import { TravelA2UI } from "../travel-a2ui.jsx"
import { CurrencyCard, WeatherCard } from "./travel-cards"
import { SampleLookup, sampleDefaults } from "./sample-lookup"
import { Bubble, BubbleContent } from "./ui/bubble"
import { Button } from "./ui/button"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger,
} from "./ui/dropdown-menu"
import { Empty, EmptyHeader, EmptyMedia, EmptyTitle } from "./ui/empty"
import { InputGroup, InputGroupAddon, InputGroupButton, InputGroupTextarea } from "./ui/input-group"
import { Message, MessageContent } from "./ui/message"
import {
  MessageScroller, MessageScrollerButton, MessageScrollerContent, MessageScrollerItem,
  MessageScrollerProvider, MessageScrollerViewport,
} from "./ui/message-scroller"
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "./ui/tooltip"
import type { SampleQuery, TravelMessage, TravelOptions } from "./travel-types"
import "./chat.css"

const transport = new DefaultChatTransport<TravelMessage>({
  api: "/api/travel/chat",
  headers: { "X-A2UI-Generate": "1" },
  prepareSendMessagesRequest: ({ body, messages }) => {
    const previous = messages
      .flatMap((message) => message.parts)
      .findLast((part) => part.type === "data-a2ui" && part.data.plan !== undefined)
    const history = messages.slice(0, -1)
      .filter((message) => message.role === "user" || message.role === "assistant")
      .slice(-6)
      .map((message) => ({ role: message.role, text: getMessageText(message).slice(0, 220) }))
      .filter((message) => message.text)
    return { body: { ...body, history, previousPlan: previous?.type === "data-a2ui" ? previous.data.plan : undefined } }
  },
})

// Motion, scroll anchoring, and composer structure follow the upstream Base Rhea ChatDemo.
const MotionMessageScrollerItem = motion.create(MessageScrollerItem)
const slideUp = {
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.26, ease: [0.16, 1, 0.3, 1] as const } },
}

function getMessageText(message: TravelMessage) {
  return message.parts.map((part) => part.type === "text" ? part.text : "").join("")
}

function errorMessage(error: Error) {
  try {
    return JSON.parse(error.message).error || error.message
  } catch {
    return error.message
  }
}

function TravelChat({ options }: { options: TravelOptions }) {
  const { messages, sendMessage, setMessages, status, error, clearError, stop } = useChat<TravelMessage>({ transport })
  const [draft, setDraft] = React.useState("")
  const [sampleOpen, setSampleOpen] = React.useState(false)
  const formRef = React.useRef<HTMLFormElement>(null)
  const inputRef = React.useRef<HTMLTextAreaElement>(null)
  const shouldReduceMotion = useReducedMotion()
  const busy = status === "submitted" || status === "streaming"
  const canSend = draft.trim().length > 0 && !busy

  function send(text: string, query: SampleQuery, question = "") {
    if (busy) return
    clearError()
    void sendMessage({ text }, { body: { query, question } })
  }

  function submitForm(formId: string, text: string, submission: { name: string; context: object }) {
    if (busy) return
    clearError()
    void sendMessage({ text, metadata: { formId } }, { body: { query: sampleDefaults(options), question: "", submission } })
  }

  // A form stays closed once sent, and opens again if that request failed.
  function isSubmitted(formId: string) {
    const index = messages.findLastIndex((message) => (message.metadata as { formId?: string } | undefined)?.formId === formId)
    return index >= 0 && !(error && index === messages.length - 1)
  }

  // Only the newest reply that has UI stays interactive. Text-only replies leave it open.
  const activeId = messages.findLast((message) => message.parts.some((part) => part.type === "data-a2ui"))?.id

  const openTripForm = () => submitForm("start", "여행 조건 입력 폼 열기", { name: "submit_restart", context: {} })

  function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canSend) return
    const question = draft.trim()
    setDraft("")
    send(question, sampleDefaults(options), question)
  }

  function suggest(text: string) {
    setDraft(text)
    requestAnimationFrame(() => inputRef.current?.focus())
  }

  return (
    <MessageScrollerProvider>
      <div className="relative flex w-full flex-col gap-4">
        <div className="flex h-dvh w-full flex-col gap-2">
          <div className="flex items-center justify-between gap-4 px-4 pt-3 sm:px-8">
            <div className="flex flex-col gap-1">
              <div className="font-medium">여행 채팅</div>
            </div>
            <Tooltip>
              <TooltipTrigger render={
                <Button
                  variant="outline"
                  size="icon"
                  aria-label="새 채팅"
                  onClick={() => {
                    setMessages([])
                    clearError()
                    setDraft("")
                    setSampleOpen(false)
                  }}
                  disabled={busy}
                />
              }>
                <RotateCwIcon />
              </TooltipTrigger>
              <TooltipContent><p>새 채팅</p></TooltipContent>
            </Tooltip>
          </div>
          <section aria-label="Travel conversation" aria-busy={busy} className="min-h-0 flex-1">
            {messages.length === 0 ? (
              <Empty className="h-full">
                <EmptyHeader>
                  <EmptyMedia variant="icon"><MessageCircleDashedIcon /></EmptyMedia>
                  <EmptyTitle>어디로 여행하시나요?</EmptyTitle>
                </EmptyHeader>
                <Button type="button" variant="outline" onClick={openTripForm}>
                  <ListChecksIcon /> 조건 입력하기
                </Button>
              </Empty>
            ) : (
              <MessageScroller>
                <MessageScrollerViewport>
                  <MessageScrollerContent aria-busy={busy} className="gap-4 px-4 py-0 sm:px-8">
                    {messages.map((message) => message.role === "user" ? (
                      <MotionMessageScrollerItem
                        key={message.id}
                        messageId={message.id}
                        scrollAnchor
                        variants={slideUp}
                        initial={shouldReduceMotion ? false : "initial"}
                        animate="animate"
                      >
                        <Message align="end">
                          <MessageContent>
                            <Bubble align="end" variant="muted">
                              <BubbleContent className="whitespace-pre-line">{getMessageText(message)}</BubbleContent>
                            </Bubble>
                          </MessageContent>
                        </Message>
                      </MotionMessageScrollerItem>
                    ) : (
                      <MessageScrollerItem key={message.id} messageId={message.id}>
                        <Message>
                          <MessageContent className="gap-3">
                            {message.parts.map((part, index) => {
                              if (part.type === "text") {
                                return <Streamdown key={index} controls={false} className="w-full min-w-0">{part.text}</Streamdown>
                              }
                              if (part.type === "data-weather") return <WeatherCard key={part.id} data={part.data} />
                              if (part.type === "data-currency") return <CurrencyCard key={part.id} data={part.data} />
                              if (part.type === "data-a2ui") {
                                const formId = `${message.id}/${part.id}`
                                // A form that was passed over leaves nothing to record.
                                if (message.id !== activeId && part.id?.endsWith("-form") && !isSubmitted(formId)) return null
                                return (
                                  <TravelA2UI
                                    key={part.id}
                                    messages={part.data.messages}
                                    locked={isSubmitted(formId)}
                                    closed={message.id !== activeId}
                                    onSubmit={(text: string, submission: { name: string; context: object }) => submitForm(formId, text, submission)}
                                  />
                                )
                              }
                              return null
                            })}
                          </MessageContent>
                        </Message>
                      </MessageScrollerItem>
                    ))}
                  </MessageScrollerContent>
                </MessageScrollerViewport>
                <MessageScrollerButton />
              </MessageScroller>
            )}
          </section>
          <div className="grid shrink-0 gap-2 px-4 pb-3 sm:px-8">
            {busy && <p role="status" className="text-sm text-muted-foreground">답변을 준비하는 중입니다.</p>}
            {error && <p role="alert" className="text-sm text-destructive">{errorMessage(error)}</p>}
            {sampleOpen && <SampleLookup options={options} busy={busy} onLookup={(query, text) => {
              send(text, query)
              setSampleOpen(false)
            }} />}
            <form ref={formRef} onSubmit={onSubmit} className="w-full">
              <InputGroup>
                <InputGroupTextarea
                  ref={inputRef}
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  placeholder="예: 오사카 3일 여행 동선을 추천해줘."
                  aria-label="여행 질문"
                  maxLength={500}
                  className="min-h-10"
                  onKeyDown={(event) => {
                    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                      event.preventDefault()
                      formRef.current?.requestSubmit()
                    }
                  }}
                />
                <InputGroupAddon align="block-end" className="pt-1">
                  <DropdownMenu>
                    <DropdownMenuTrigger render={
                      <InputGroupButton aria-label="여행 옵션" type="button" size="icon-sm" variant="outline" />
                    }>
                      <PlusIcon />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="start" side="top">
                      <DropdownMenuItem onClick={() => suggest("도쿄 3일 여행 동선을 추천해줘.")}>
                        <MapIcon /> 여행 동선
                      </DropdownMenuItem>
                      <DropdownMenuItem onClick={() => suggest("이번 주 오사카와 파리 날씨를 비교해줘.")}>
                        <CloudSunIcon /> 날씨 비교
                      </DropdownMenuItem>
                      <DropdownMenuItem onClick={() => suggest("방콕 쇼핑몰과 지도를 보여줘.")}>
                        <GlobeIcon /> 쇼핑몰과 지도
                      </DropdownMenuItem>
                      <DropdownMenuSeparator />
                      <DropdownMenuItem onClick={openTripForm}>
                        <ListChecksIcon /> 여행 조건 입력 폼
                      </DropdownMenuItem>
                      <DropdownMenuItem onClick={() => setSampleOpen((open) => !open)}>
                        <TableIcon /> 날씨·환율 샘플 직접 조회
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                  {busy ? (
                    <InputGroupButton type="button" variant="default" size="icon-sm" className="ml-auto" onClick={() => void stop()}>
                      <SquareIcon />
                      <span className="sr-only">중지</span>
                    </InputGroupButton>
                  ) : (
                    <InputGroupButton type="submit" variant="default" size="icon-sm" disabled={!canSend} className="ml-auto">
                      <ArrowUpIcon />
                      <span className="sr-only">보내기</span>
                    </InputGroupButton>
                  )}
                </InputGroupAddon>
              </InputGroup>
            </form>
          </div>
        </div>
      </div>
    </MessageScrollerProvider>
  )
}

function TravelApp() {
  const [options, setOptions] = React.useState<TravelOptions | null>(null)
  const [failed, setFailed] = React.useState(false)

  React.useEffect(() => {
    const controller = new AbortController()
    fetch("/api/travel/options", { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error("Travel API unavailable")
        return response.json()
      })
      .then(setOptions)
      .catch(() => { if (!controller.signal.aborted) setFailed(true) })
    return () => controller.abort()
  }, [])

  return (
    <TooltipProvider>
      <main className="mx-auto h-dvh w-full max-w-4xl">
        <div data-slot="preview" className="h-full overflow-hidden bg-background sm:border-x">
          {options ? <TravelChat options={options} /> : (
            <p role="status" className="p-8 text-sm text-muted-foreground">
              {failed ? "여행 API에 연결할 수 없습니다. 서버를 실행한 뒤 새로고침해 주세요." : "여행 채팅을 불러오는 중입니다."}
            </p>
          )}
        </div>
      </main>
    </TooltipProvider>
  )
}

createRoot(document.querySelector("#travel-app")!).render(<TravelApp />)
