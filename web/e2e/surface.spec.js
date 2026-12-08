import { expect, test } from '@playwright/test';

test('renders A2UI data and switches scenarios without horizontal overflow', async ({ page }) => {
  const failures = [];
  page.on('pageerror', (error) => failures.push(error.message));
  await page.goto('/');
  await page.getByRole('button', { name: 'Welcome message' }).click();
  await expect(page.getByText('Your next conversation starts here', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: /Project status/ }).click();
  await expect(page.getByText('Your project is ready to explore', { exact: true })).toBeVisible();
  await expect(page.getByText('Your next conversation starts here', { exact: true })).toBeVisible();
  const latest = page.locator('.turn').last();
  await latest.getByText('View the message').click();
  await expect(latest.locator('pre')).toContainText('updateDataModel');
  await page.getByRole('button', { name: 'New chat' }).click();
  await expect(page.locator('.turn')).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect(failures).toEqual([]);
});

test('explains how to recover if the API is unavailable', async ({ page }) => {
  await page.route('**/api/scenarios/**', (route) => route.abort());
  await page.goto('/');
  await page.getByRole('button', { name: 'Welcome message' }).click();
  await expect(page.getByRole('status')).toContainText('Start the local API');
});

test('sends an A2UI action and patches the existing surface', async ({ page, request }) => {
  const demo = await request.get('/api/scenarios/welcome');
  const initial = await demo.json();
  initial[1].updateComponents.components[0].children.push('regenerate');
  initial[1].updateComponents.components.push(
    { id: 'regenerate', component: 'Button', child: 'regenerate_label', action: { event: { name: 'regenerate' } } },
    { id: 'regenerate_label', component: 'Text', text: 'Generate again' },
  );
  const update = structuredClone(initial[2]);
  update.updateDataModel.value.detail = 'Updated welcome text';
  await page.route('**/api/generate', (route) => route.fulfill({ json: initial }));
  await page.route('**/api/actions', async (route) => {
    expect(route.request().postDataJSON()).toMatchObject({
      version: '1.0',
      action: { name: 'regenerate', surfaceId: 'demo', sourceComponentId: 'regenerate' },
    });
    await route.fulfill({ json: [update] });
  });

  await page.goto('/');
  await page.getByRole('button', { name: 'Generate with an LLM' }).click();
  await expect(page.getByRole("button", { name: "Generate again" })).toBeVisible();
  await page.locator('a2ui-surface').evaluate((surface) => surface.dataset.original = 'true');
  await page.getByRole('button', { name: 'Generate again' }).click();
  await expect(page.getByText('Updated welcome text', { exact: true })).toBeVisible();
  await expect(page.locator('a2ui-surface')).toHaveAttribute('data-original', 'true');
});

test('filters transaction statistics and compares a what-if projection', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Budget dashboard' }).click();
  await expect(page.locator('[data-slot=card]').filter({ hasText: 'Spend overview' })).toBeVisible();
  await expect(page.getByText(/^216 transactions/)).toBeVisible();
  await page.getByRole('button', { name: 'Platform', exact: true }).click();
  await expect(page.getByText(/^72 transactions/)).toBeVisible();
  await page.getByRole('button', { name: 'Cloud', exact: true }).click();
  await expect(page.getByText(/^18 transactions/)).toBeVisible();
  await page.getByRole('button', { name: 'Oct–Dec', exact: true }).click();
  await expect(page.getByText(/^9 transactions/)).toBeVisible();
  await expect(page.locator(".surface").getByText(/Median .*P90/)).toBeVisible();
  await page.getByRole('button', { name: 'Increase budget by $5,000' }).click();
  await expect(page.getByText(/^Portfolio budget: \$85,000/)).toBeVisible();
  await page.getByRole('button', { name: 'Model expenses +10%' }).click();
  await expect(page.getByText(/^Filtered projection: .*\(\+10% scenario\)/)).toBeVisible();
  await page.getByRole('button', { name: 'Reset simulation' }).click();
  await expect(page.getByText(/^Filtered projection: .*\(baseline\)/)).toBeVisible();
});
