import { expect, test } from '@playwright/test';

test('renders country and date-specific weather and currency parts in chat', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('link', { name: '여행 채팅' }).click();
  await page.getByRole('button', { name: '여행 옵션' }).click();
  await page.getByRole('menuitem', { name: '날씨·환율 샘플 직접 조회' }).click();
  await page.getByLabel('Country').selectOption('JP');
  await page.getByLabel('Snapshot date').fill('2026-12-05');
  await page.getByLabel('Convert to').selectOption('KRW');
  await page.getByRole('button', { name: 'Look up data' }).click();

  const conversation = page.getByRole('region', { name: 'Travel conversation' });
  const weather = conversation.locator('[data-slot=card]').filter({ hasText: 'Daily weather' });
  const currency = conversation.locator('[data-slot=card]').filter({ hasText: 'Exchange rates' });
  await expect(weather).toContainText('Tokyo, Japan');
  await expect(weather.getByRole('row')).toHaveCount(8);
  await expect(weather.getByRole('rowheader', { name: '2026-12-05' })).toBeVisible();
  await expect(currency).toContainText('JPY → KRW');
  await expect(currency.getByRole('row')).toHaveCount(8);
  await expect(conversation).toHaveAttribute('aria-busy', 'false');

  await page.getByRole('button', { name: '여행 옵션' }).click();
  await page.getByRole('menuitem', { name: '날씨·환율 샘플 직접 조회' }).click();
  await page.getByLabel('Country').selectOption('FR');
  await page.getByLabel('Snapshot date').fill('2026-11-23');
  await page.getByLabel('Show', { exact: true }).selectOption('weather');
  await page.getByRole('button', { name: 'Look up data' }).click();
  await expect(weather.last()).toContainText('Paris, France');
  await expect(weather.last().getByRole('row')).toHaveCount(2);
  await expect(currency).toHaveCount(1);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('sends the itinerary request and city clarification with the next chat turn', async ({ page }) => {
  const turns = [];
  await page.route('**/api/travel/chat', (route) => {
    turns.push(route.request().postDataJSON());
    const reply = turns.length === 1 ? '어느 도시를 볼까요?' : '도쿄 3일 동선';
    const events = [
      { type: 'start' },
      { type: 'text-start', id: 'text' },
      { type: 'text-delta', id: 'text', delta: reply },
      { type: 'text-end', id: 'text' },
      { type: 'finish' },
    ];
    return route.fulfill({
      headers: { 'Content-Type': 'text/event-stream', 'x-vercel-ai-ui-message-stream': 'v1' },
      body: events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join('') + 'data: [DONE]\n\n',
    });
  });

  await page.goto('/travel.html');
  const input = page.getByLabel('여행 질문');
  await expect(page.locator('[data-slot=input-group]')).toBeVisible();
  const send = page.getByRole('button', { name: '보내기', exact: true });
  await input.fill('3일치 여행계획 짜줘');
  await send.click();
  await expect(page.getByText('어느 도시를 볼까요?', { exact: true })).toBeVisible();
  await input.fill('도쿄');
  await send.click();
  await expect(page.getByText('도쿄 3일 동선', { exact: true })).toBeVisible();
  expect(turns[1].history).toEqual([
    { role: 'user', text: '3일치 여행계획 짜줘' },
    { role: 'assistant', text: '어느 도시를 볼까요?' },
  ]);
  expect(turns[1].question).toBe('도쿄');
});

test('submits A2UI forms from trip conditions to a confirmed itinerary', async ({ page }) => {
  // Uses the live city, place and weather services.
  test.setTimeout(120_000);
  await page.route('https://tile.openstreetmap.org/**', (route) => route.abort());
  await page.goto('/travel.html');
  await page.getByRole('button', { name: '조건 입력하기' }).click();
  const surfaces = page.getByRole('region', { name: '조합된 여행 정보' });

  // An incomplete submit reports why and leaves the form usable.
  await surfaces.nth(0).getByRole('button', { name: '일정 만들기' }).click();
  await expect(page.getByRole('alert')).toContainText('도시를 입력하고');

  await surfaces.nth(0).getByLabel('도시').fill('Osaka');
  await surfaces.nth(0).getByRole('slider').press('End');
  await surfaces.nth(0).getByRole('button', { name: '일정 만들기' }).click();
  await expect(page.getByText('오사카 | 5일 동선 → 날씨', { exact: true })).toBeVisible({ timeout: 90_000 });
  // The answered form turns into a read-only record.
  await expect(surfaces.nth(0).getByRole('button', { name: '일정 만들기' })).toHaveCount(0);
  await expect(surfaces.nth(0).getByRole('textbox')).toHaveCount(0);
  await expect(surfaces.nth(0)).toContainText('Osaka');
  const pins = surfaces.nth(1).getByRole('region', { name: '오사카 동선 지도' }).locator('.route-pin');
  await expect(pins.first()).toBeVisible();
  const count = await pins.count();
  expect(count).toBeGreaterThan(2);

  const next = surfaces.nth(2);
  await next.getByRole('button', { pressed: true }).first().click();
  await next.getByLabel('메모 (선택)').fill('늦게 출발');
  await next.getByRole('button', { name: '일정 확정' }).click();
  await expect(page.getByText(`${count - 1}곳으로 일정을 확정했습니다.`, { exact: true })).toBeVisible();
  await expect(surfaces.nth(3)).toContainText('메모: 늦게 출발');
  await expect(surfaces.nth(1).getByRole('region', { name: '오사카 동선 지도' })).toHaveCount(0);
  await expect(surfaces.nth(2).getByRole('button', { name: '일정 확정' })).toHaveCount(0);
  await expect(surfaces.nth(3).getByRole('button', { name: '새 조건으로 다시 만들기' })).toBeVisible();
  expect(await page.evaluate(() => {
    const box = document.querySelector('[data-slot=preview]').getBoundingClientRect();
    return Math.round(box.height) === innerHeight && document.documentElement.scrollHeight <= innerHeight;
  })).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
