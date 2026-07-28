# Method Resolution Order in SmartLMS

Multiple inheritance is only safe if you know **which** method runs and **in
what order**. Python answers that with the MRO, computed by the C3
linearisation. This document walks the real hierarchy, not a textbook one, and
[`tests/test_oop_concepts.py`](../tests/test_oop_concepts.py) asserts the result
so a future refactor that reorders the bases fails CI.

## The hierarchy

```python
class Entity(Identifiable, ABC):      ...   # domain/base.py
class User(Entity):                   ...   # domain/user.py
class Staff(User):                    ...
class ReportingMixin:                 ...   # plain object subclass
class AuditableMixin:                 ...   # plain object subclass
class Librarian(Staff, ReportingMixin, AuditableMixin): ...
class HeadLibrarian(Librarian):       ...
```

## The answer

```pycon
>>> from smartlms.domain.user import Librarian
>>> [cls.__name__ for cls in Librarian.mro()]
['Librarian', 'Staff', 'User', 'Entity', 'Identifiable', 'ABC',
 'ReportingMixin', 'AuditableMixin', 'object']
```

`Librarian.__mro__` is the same tuple; `.mro()` is the callable form.

## Working out C3 by hand

C3 says: the linearisation of a class is the class itself, followed by the
**merge** of the linearisations of its bases plus the list of bases in order.
The merge repeatedly takes the head of the first list that does **not** appear
in the *tail* (anything after the head) of any other list.

Start with what we already know:

```
L[object]           = [object]
L[ABC]              = [ABC, object]
L[Identifiable]     = [Identifiable, ABC, object]
L[Entity]           = [Entity, Identifiable, ABC, object]
L[User]             = [User, Entity, Identifiable, ABC, object]
L[Staff]            = [Staff, User, Entity, Identifiable, ABC, object]
L[ReportingMixin]   = [ReportingMixin, object]
L[AuditableMixin]   = [AuditableMixin, object]
```

Now the interesting one:

```
L[Librarian] = Librarian + merge( L[Staff],
                                  L[ReportingMixin],
                                  L[AuditableMixin],
                                  [Staff, ReportingMixin, AuditableMixin] )
```

| Step | Candidate (head of first list) | In the tail of another list? | Action |
|---|---|---|---|
| 1 | `Staff` | no | **take** `Staff` |
| 2 | `User` | no | **take** `User` |
| 3 | `Entity` | no | **take** `Entity` |
| 4 | `Identifiable` | no | **take** `Identifiable` |
| 5 | `ABC` | no | **take** `ABC` |
| 6 | `object` | **yes** — it is in the tail of `L[ReportingMixin]` and `L[AuditableMixin]` | skip; move to the next list |
| 7 | `ReportingMixin` (head of list 2) | no | **take** `ReportingMixin` |
| 8 | `object` | yes, still in `L[AuditableMixin]`'s tail | skip |
| 9 | `AuditableMixin` (head of list 3) | no | **take** `AuditableMixin` |
| 10 | `object` | no lists left with it in a tail | **take** `object` |

Result:

```
Librarian → Staff → User → Entity → Identifiable → ABC
          → ReportingMixin → AuditableMixin → object
```

Two things worth noticing:

1. **`object` comes last**, always. That is the whole point of step 6: C3 will
   not place a class before any of its subclasses.
2. **The mix-ins come after the whole `Staff` branch**, because they were listed
   after `Staff` in the bases. Reversing the bases to
   `Librarian(ReportingMixin, AuditableMixin, Staff)` would put the mix-ins
   first, so a mix-in method would shadow a `Staff` method of the same name.
   That is a real behavioural change, which is why the order is pinned by a test.

`HeadLibrarian` simply prefixes itself:

```
HeadLibrarian → Librarian → Staff → User → Entity → Identifiable → ABC
              → ReportingMixin → AuditableMixin → object
```

## What the MRO does at construction time

`Librarian(...)` calls one `super().__init__(**kwargs)`, and each class along
the MRO forwards what it does not consume:

```
Librarian.__init__          consumes nothing, forwards everything
  → Staff.__init__          consumes employee_id, department
    → User.__init__         consumes user_id, name, email, password_hash, …
      → Entity.__init__     consumes nothing
        (Identifiable and ABC define no __init__, so lookup continues)
        → ReportingMixin.__init__    sets _reports_generated = 0
          → AuditableMixin.__init__  consumes audit_log, creates an AuditLog
            → object.__init__        end of the chain
```

Every class runs **exactly once**, and only because every one of them accepts
`**kwargs` and calls `super().__init__(**kwargs)`. Two ways to break it:

```python
# BROKEN 1: explicit parent call skips the mix-ins entirely
class Librarian(Staff, ReportingMixin, AuditableMixin):
    def __init__(self, ...):
        Staff.__init__(self, ...)      # ReportingMixin.__init__ never runs
        # → librarian.audit_log raises AttributeError on first use

# BROKEN 2: a class that does not forward stops the chain dead
class ReportingMixin:
    def __init__(self, **kwargs):
        self._reports_generated = 0
        # no super().__init__(**kwargs) → AuditableMixin never initialises
```

`test_cooperative_init_runs_every_class_once` catches both: it asserts that a
constructed `Librarian` has `employee_id` (Staff), `name` (User),
`reports_generated` (ReportingMixin) *and* `audit_log` (AuditableMixin).

## The diamond

Our hierarchy converges on `object`, which is the diamond every Python class is
part of. Here is the classic shape in isolation — this exact code is executed by
`test_diamond_super_calls_each_class_exactly_once`:

```python
class Base:
    def __init__(self, **kwargs):
        calls.append("Base")
        super().__init__(**kwargs)

class Left(Base):
    def __init__(self, **kwargs):
        calls.append("Left")
        super().__init__(**kwargs)

class Right(Base):
    def __init__(self, **kwargs):
        calls.append("Right")
        super().__init__(**kwargs)

class Bottom(Left, Right):          # ← the diamond closes here
    def __init__(self, **kwargs):
        calls.append("Bottom")
        super().__init__(**kwargs)

Bottom()
# calls == ["Bottom", "Left", "Right", "Base"]
```

```
      Base
     /    \
   Left   Right
     \    /
     Bottom
```

`Bottom.mro()` is `[Bottom, Left, Right, Base, object]`. The important result is
**`Base` runs once, not twice**, even though there are two paths to it:
`super()` is not "call my parent", it is "call the next class in *this
instance's* MRO". Inside `Left.__init__`, `super()` resolves to `Right` — a
class `Left` knows nothing about — because that is what comes next in
`Bottom`'s MRO. With explicit parent calls (`Base.__init__(self)` in both `Left`
and `Right`), `Base` would run **twice**, which is how "my counter is doubled"
bugs are born.

## Where else the MRO matters here

* **`Transaction` subclasses** — a shallow hierarchy, but `to_row()` calls
  `super().to_row()` to add subclass fields to the base payload.
* **`Member.to_row`** — same pattern up `User`.
* **`TorchEmbeddingRecommender(RecommendationStrategy, nn.Module)`** — the
  real-world case. `RecommendationStrategy` defines no `__init__`, so
  `super().__init__()` resolves along the MRO to `nn.Module.__init__`, which
  sets up `_parameters` and `_modules`. Skip it and every `nn.Embedding` you
  assign is invisible to the optimizer: the model trains nothing, silently.
