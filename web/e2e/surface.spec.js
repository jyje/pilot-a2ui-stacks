import { expect, test } from '@playwright/test';

test('renders A2UI data and switches scenarios without horizontal overflow', async ({ page }) => {
  const failures = [];
  page.on('pageerror', (error) => failures.push(error.message));
  await page.goto('/');
  await expect(page.getByText('Your next conversation starts here', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: /Project status/ }).click();
  await expect(page.getByText('Your project is ready to explore', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: /Project status/ })).toHaveAttribute('aria-pressed', 'true');
  await page.getByText('View the message').click();
  await expect(page.locator('#wire-content')).toContainText('updateDataModel');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect(failures).toEqual([]);
});

test('explains how to recover if the API is unavailable', async ({ page }) => {
  await page.route('**/api/scenarios/**', (route) => route.abort());
  await page.goto('/');
  await expect(page.getByText('The example could not be loaded.')).toBeVisible();
  await expect(page.getByRole('status')).toContainText('Start the local API');
});
