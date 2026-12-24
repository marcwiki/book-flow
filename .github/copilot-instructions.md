# Book-Flow Architecture & Maintainability Standards
- **Domain-Driven Design**: `.book` (`LivingBook`) is a self-contained portable archive with `governance/team.json`, `.queue/` delta sync, and Typst/XLIFF content. `BookShop` (`ShopSession`) is a separate domain managing catalog, orders, and watermarked fulfillment.
- **Presenter Pattern**: All UI state and business logic must live in `source/services/*_session.py` (`AuthorSession`, `TranslatorSession`, `GovernanceSession`, `ShopSession`), keeping `source/interfaces/tui/` (Textual) and `source/interfaces/gui/` (NiceGUI) thin and declarative.
- **1:1 Identity Model**: `actor_id` (email) and `node_id` (peer queue lane) map 1:1.
- **Code Quality Focus**: Check for cyclic dependencies, oversized modules, duplicated logic between TUI and GUI, missing error handling in UI event callbacks, and uncovered edge cases in permissions/delegation.
