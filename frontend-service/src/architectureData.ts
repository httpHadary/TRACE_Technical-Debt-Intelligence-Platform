import type { Risk } from "./data"

export type N = { id: string
  cl: string
  x: number
  y: number
  r: number
  risk: Risk
  kind?: 'root' | 'leaf'
  cx: number
  churn: number
  debt?: string }
export const archNodes: N[] = [
  { id: 'PaymentController', cl: 'payment/api', x: 130, y: 120, r: 17, risk: 'High', cx: 15, churn: 44, debt: 'TD-103' },
  { id: 'InvoiceMapper', cl: 'payment/api', x: 230, y: 190, r: 9, risk: 'Low', kind: 'leaf', cx: 6, churn: 12 },
  { id: 'PaymentService', cl: 'payment/core', x: 470, y: 150, r: 27, risk: 'High', cx: 24, churn: 86, debt: 'TD-101' },
  { id: 'RetryPolicy', cl: 'payment/core', x: 580, y: 85, r: 10, risk: 'Medium', kind: 'leaf', cx: 8, churn: 22 },
  { id: 'PaymentValidator', cl: 'payment/core', x: 400, y: 245, r: 9, risk: 'Low', kind: 'leaf', cx: 7, churn: 9 },
  { id: 'LedgerReconciler', cl: 'payment/ledger', x: 440, y: 430, r: 17, risk: 'Medium', cx: 21, churn: 33, debt: 'TD-106' },
  { id: 'LedgerRepository', cl: 'payment/ledger', x: 570, y: 465, r: 10, risk: 'Low', kind: 'leaf', cx: 5, churn: 6 },
  { id: 'AuthService', cl: 'auth', x: 770, y: 130, r: 21, risk: 'High', cx: 19, churn: 61, debt: 'TD-102' },
  { id: 'SessionCache', cl: 'auth', x: 810, y: 205, r: 8, risk: 'Low', kind: 'leaf', cx: 6, churn: 7 },
  { id: 'OrderService', cl: 'order/core', x: 760, y: 360, r: 19, risk: 'Medium', kind: 'root', cx: 17, churn: 52, debt: 'TD-104' },
  { id: 'OrderHandler', cl: 'order/core', x: 825, y: 465, r: 9, risk: 'Low', kind: 'leaf', cx: 8, churn: 14 },
  { id: 'UserRepository', cl: 'user/data', x: 130, y: 400, r: 12, risk: 'Medium', cx: 9, churn: 18, debt: 'TD-105' },
  { id: 'UserEntity', cl: 'user/data', x: 230, y: 455, r: 8, risk: 'Low', kind: 'leaf', cx: 4, churn: 3 },
]
export const clusters = [
  { n: 'payment/api', x: 40, y: 50, w: 260, h: 200 }, { n: 'payment/core', x: 340, y: 50, w: 300, h: 250 }, { n: 'payment/ledger', x: 340, y: 340, w: 300, h: 160 },
  { n: 'auth', x: 680, y: 50, w: 190, h: 200 }, { n: 'order/core', x: 680, y: 290, w: 190, h: 210 }, { n: 'user/data', x: 40, y: 320, w: 260, h: 180 },
]
export const edges: [string, string][] = [
  ['PaymentController', 'PaymentService'], ['PaymentService', 'LedgerReconciler'], ['LedgerReconciler', 'PaymentController'], ['PaymentController', 'InvoiceMapper'],
  ['PaymentService', 'RetryPolicy'], ['PaymentService', 'PaymentValidator'], ['PaymentService', 'AuthService'], ['AuthService', 'SessionCache'], ['AuthService', 'UserRepository'],
  ['OrderService', 'PaymentService'], ['OrderService', 'OrderHandler'], ['OrderService', 'UserRepository'], ['LedgerReconciler', 'LedgerRepository'], ['UserRepository', 'UserEntity'], ['PaymentController', 'LedgerRepository'],
]
export const cycle = ['PaymentService', 'LedgerReconciler', 'PaymentController']
export const architectureEdges = edges
