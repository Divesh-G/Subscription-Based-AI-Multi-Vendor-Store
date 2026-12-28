# Screen inventory (22 screens)

Open `design/interface-design.html`. Each screen shows an annotation strip with the data below. Screenshots in `design/screens/`.

## Customer
| Code | Screen | Route | Components | API | Algorithm |
|---|---|---|---|---|---|
| C1 | Home | / | Header, Hero, CategoryMosaic, ProductRail, VendorRows, TrendingList, BecomeVendor, TrustStrip, Footer | GET home/ | Recommender ("Picked for you"), Trust Score on stores |
| C2 | Search results | /search?q= | SearchBar, FilterPanel (category, price, min trust, delivery), ProductCard, Pagination, DidYouMean | GET search/ | Typo-tolerant search |
| C3 | Product detail | /products/:slug | Gallery, VariantPicker, PriceBlock, DeliveryBox, TrustBreakdown, CompareBand, SpecTable, Reviews, ProductRail | GET products/:slug/, reviews/, recommendations/ | Trust Score, Recommender |
| C4 | Compare sellers | /products/:slug/compare | NeedsPanel (budget, min RAM, rank), BestPickBanner, OfferTable, AlternativesMatrix | GET products/:slug/compare/ | Offer comparison, alternatives |
| C5 | Cart | /cart | VendorGroup, QtyStepper, CouponField, OrderSummary | GET/PATCH cart/ | none |
| C6 | Checkout | /checkout | StepBar, AddressForm (province, district, municipality, ward), PaymentOptions (Khalti, eSewa, COD), OrderSummary | POST checkout/, payments/* | none |
| C7 | Order tracking | /orders/:number | StatusTimeline (Placed, Packed, Shipped, Delivered), VendorGroup, PaymentBox, CancelButton | GET orders/:number/, POST cancel/ | none |
| C8 | Plus membership | /plus | PlanOptions, BenefitList, FAQ | GET plus/plans/, POST plus/start-trial/ | none |
| C9 | Log in / sign up | /login | SplitPanel, Tabs, RoleChoice | POST auth/* | none |
| C10 | Account and orders | /account | SideNav, OrdersTable, PlusStatusCard | GET orders/, plus/me/ | none |
| C11 | Vendor storefront | /vendors/:slug | StoreHeader, TrustScoreCard, ProductGrid | GET vendors/:slug/ | Trust Score |

## Vendor
| Code | Screen | Route | Components | API | Algorithm |
|---|---|---|---|---|---|
| V1 | Apply to sell | /vendor/apply | StepBar, ShopForm, DocumentUpload, PlanChooser | POST vendors/apply/, GET vendor-plans/ | optional vendor subscription |
| V2 | Dashboard | /vendor | StatStrip, OrderQueue (Plus first), TrustSummary, LowStock | GET vendor/summary/ | Trust Score |
| V3 | Products | /vendor/products | StatusTabs, DataTable, RowActions | GET vendor/products/ | Naive Bayes flag chip |
| V4 | Add product | /vendor/products/new | ProductForm, CategorySuggestion, SpecFields, PriceCheck, MatchPrompt, ImageDrop | POST vendor/products/, classify/, spec-template/, products/match/ | Naive Bayes, matching |
| V5 | Orders | /vendor/orders | StatusTabs, OrderTable, MarkPacked etc. | GET/PATCH vendor/orders/ | Plus priority sort |
| V6 | Trust Score detail | /vendor/trust-score | ScoreHero, ComponentBars, Sparkline | GET vendor/trust-score/ | Trust Score |
| V7 | Seller plan (optional, added; not in the 22) | /vendor/plan | StatusChip, PlanPicker, pay buttons, paid periods | GET vendor/plan/, POST vendor/plan/pay/ | optional vendor subscription |

## Admin
| Code | Screen | Route | Components | API | Algorithm |
|---|---|---|---|---|---|
| A1 | Dashboard | /admin | StatStrip, DecisionList, AlgorithmResults | GET admin/summary/, algorithm-results/ | all five (results) |
| A2 | Vendor approvals | /admin/vendors | MasterDetail, ApplicationView, ApproveRejectBar | GET admin/vendors/, POST approve/reject | none |
| A3 | Match review | /admin/matches | PairCompare, ScoreBreakdown, DecisionBar | GET admin/matches/, POST confirm/split | Offer matching |
| A4 | Plans and coupons | /admin/plans | PlanEditor, CouponTable | admin/plus-plans, vendor-plans, coupons | membership |
| A6 | Refunds (added) | /admin/refunds | Tabs (to send / sent), RefundTable, Mark sent | GET admin/refunds/, POST admin/refunds/:number/done/ | none |
| A5 | Category spec templates | /admin/categories/:id/specs | CategoryTree, SpecFieldTable (weights) | GET/PUT spec-template/ | matching weights |

Not yet designed (same patterns apply): admin users table, admin flagged products list, vendor product edit (reuse V4), customer wishlist, customer review form, 404 and empty states.
