import fitz


class UndoManager:
    def __init__(self, max_history=20):
        self.undo_stack = []
        self.redo_stack = []
        self.max_history = max_history

    def _copy_doc(self, doc):
        new_doc = fitz.open()
        new_doc.insert_pdf(doc)
        return new_doc

    def push(self, doc):
        # Save current state
        self.undo_stack.append(self._copy_doc(doc))

        # Clear redo when new action happens
        self.redo_stack.clear()

        if len(self.undo_stack) > self.max_history:
            self.undo_stack.pop(0)

    def undo(self, current_doc):
        if not self.undo_stack:
            return None

        # Move current → redo stack
        self.redo_stack.append(self._copy_doc(current_doc))

        return self.undo_stack.pop()

    def redo(self, current_doc):
        if not self.redo_stack:
            return None

        # Move current → undo stack
        self.undo_stack.append(self._copy_doc(current_doc))

        return self.redo_stack.pop()