"""Definition-site type inference for Riz.

Functions are checked once where defined. Their stored type contains an input
product, an output, and polymorphic operator constraints. Calls instantiate
that type and never revisit the function body.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto

from .parse import (
    Add, And, Bind, Binding, Block, BoolLiteral, Call, Conditional, Divide,
    Equal, Expr, ForLoop, Function, GreaterOrEqual, GreaterThan, IntLiteral, LessOrEqual,
    LessThan, Match, Member, Multiply, NamedPattern, Negate, Not, NotEqual, Or,
    Pattern, ProductLiteral, ProductPattern, StringLiteral, Subtract, Use,
    Variable, VariantLiteral, WhileLoop,
)
from .result import Err, Ok, Result


@dataclass(frozen=True)
class RizTypeError: ...


@dataclass(frozen=True)
class RizNameError: ...


class Type(Enum):
    INTEGER = auto()
    RATIONAL = auto()
    BOOLEAN = auto()
    STRING = auto()
    PYTHON_VALUE = auto()
    PYTHON_ERROR = auto()


@dataclass(frozen=True, eq=False)
class TypeVariable: ...


@dataclass(frozen=True)
class _NeverReturns: ...


NEVER_RETURNS = _NeverReturns()


@dataclass(frozen=True)
class ProductType:
    items: tuple[RizType, ...]


@dataclass(frozen=True)
class IteratorType:
    item: RizType


@dataclass(frozen=True, eq=False)
class _IntMapType: ...


INT_MAP_TYPE = _IntMapType()


@dataclass(frozen=True)
class ModuleType:
    """A module's statically known exported interface."""

    members: tuple[tuple[str, RizType], ...]


@dataclass(frozen=True)
class VariantDefinition:
    name: str
    parameters: int
    constructors: tuple[tuple[str, int | None], ...]


@dataclass(frozen=True)
class VariantType:
    definition: VariantDefinition
    arguments: tuple[RizType, ...]


OPTION = VariantDefinition("Option", 1, (("Some", 0), ("None", None)))
RESULT = VariantDefinition("Result", 2, (("Ok", 0), ("Err", 1)))
_CONSTRUCTORS = {
    constructor: (definition, payload)
    for definition in (OPTION, RESULT)
    for constructor, payload in definition.constructors
}


def OptionType(item: RizType) -> VariantType:
    return VariantType(OPTION, (item,))


def ResultType(success: RizType, failure: RizType) -> VariantType:
    return VariantType(RESULT, (success, failure))


@dataclass(frozen=True)
class Constraint:
    operation: str
    terms: tuple[RizType, ...]


@dataclass(frozen=True, eq=False)
class FunctionType:
    input: ProductType
    output: RizType
    constraints: tuple[Constraint, ...] = ()
    variables: tuple[TypeVariable, ...] = ()


type RizType = (
    Type | TypeVariable | ProductType | IteratorType | ModuleType | VariantType
    | FunctionType | _IntMapType | _NeverReturns
)


@dataclass
class _State:
    substitutions: dict[TypeVariable, RizType] = field(default_factory=dict)
    constraints: list[Constraint] = field(default_factory=list)
    functions: dict[int, FunctionType] = field(default_factory=dict)


_I, _R, _B, _S, _PV, _PE = (
    Type.INTEGER, Type.RATIONAL, Type.BOOLEAN, Type.STRING,
    Type.PYTHON_VALUE, Type.PYTHON_ERROR,
)
_U = ProductType(())
LINE_ITERATOR_TYPE = IteratorType(_S)
STRING_LINES_SIGNATURE = FunctionType(_U, LINE_ITERATOR_TYPE)
INT_MAP_GET_SIGNATURE = FunctionType(ProductType((_I,)), OptionType(_I))
INT_MAP_WITH_ENTRY_SIGNATURE = FunctionType(ProductType((_I, _I)), INT_MAP_TYPE)
MAP_ENTRIES_ITERATOR_TYPE = IteratorType(ProductType((_I, _I)))
INT_MAP_ENTRIES_SIGNATURE = FunctionType(_U, MAP_ENTRIES_ITERATOR_TYPE)
_NUMERIC_PAIRS = ((_I, _I), (_I, _R), (_R, _I), (_R, _R))


def _arithmetic_signatures() -> tuple[tuple[RizType, ...], ...]:
    return tuple((a, b, _I if a is _I and b is _I else _R) for a, b in _NUMERIC_PAIRS)


_SIGNATURES: dict[str, tuple[tuple[RizType, ...], ...]] = {
    "negate": ((_I, _I), (_R, _R)),
    "add": _arithmetic_signatures(),
    "subtract": _arithmetic_signatures(),
    "multiply": _arithmetic_signatures(),
    "divide": tuple((a, b, _R) for a, b in _NUMERIC_PAIRS),
    "order": tuple((a, b, _B) for a, b in _NUMERIC_PAIRS),
    "equal": (
        (_I, _I, _B), (_I, _R, _B), (_R, _I, _B), (_R, _R, _B),
        (_B, _B, _B), (_S, _S, _B), (_U, _U, _B),
    ),
    "not": ((_B, _B),),
    "and_or": ((_B, _B, _B), (_I, _I, _I)),
    "member:numerator": ((_R, _I),),
    "member:denominator": ((_R, _I),),
    "member:lines": ((_S, STRING_LINES_SIGNATURE),),
    "member:get": ((INT_MAP_TYPE, INT_MAP_GET_SIGNATURE),),
    "member:with_entry": ((INT_MAP_TYPE, INT_MAP_WITH_ENTRY_SIGNATURE),),
    "member:entries": ((INT_MAP_TYPE, INT_MAP_ENTRIES_SIGNATURE),),
    "member:attr": (
        (_PV, FunctionType(ProductType((_S,)), ResultType(_PV, _PE))),
    ),
    "member:integer": ((_PV, FunctionType(ProductType(()), OptionType(_I))),),
    "member:boolean": ((_PV, FunctionType(ProductType(()), OptionType(_B))),),
    "member:string": ((_PV, FunctionType(ProductType(()), OptionType(_S))),),
    "member:unit": ((_PV, FunctionType(ProductType(()), OptionType(_U))),),
    "python_argument": ((_I,), (_B,), (_S,), (_PV,)),
}


def check(
    node: Expr,
    env: dict[str, RizType],
    functions: dict[int, FunctionType] | None = None,
) -> Result[RizType]:
    state = _State(functions={} if functions is None else functions)
    result = _check(node, env, state)
    if isinstance(result, Err):
        return result
    if not _solve(state):
        return Err(RizTypeError())
    return Ok(_resolve(result.value, state))


def check_call_type(function: FunctionType, argument: ProductType) -> Result[RizType]:
    """Instantiate a callable type and check one host-supplied argument product."""
    state = _State()
    instantiated = _instantiate(function)
    if instantiated.output is NEVER_RETURNS:
        return Err(RizTypeError())
    state.constraints.extend(instantiated.constraints)
    if not _unify(instantiated.input, argument, state) or not _solve(state):
        return Err(RizTypeError())
    return Ok(_resolve(instantiated.output, state))


def types_compatible(left: RizType, right: RizType) -> bool:
    """Whether two public type handles can describe the same value."""
    state = _State()
    return _unify(left, right, state) and _solve(state)


def _check(node: Expr, env: dict[str, RizType], state: _State) -> Result[RizType]:
    match node:
        case Binding(target, value):
            inferred = _check(value, env, state)
            if isinstance(inferred, Err):
                return inferred
            if not _bind_pattern(target, inferred.value, env, state):
                return Err(RizTypeError())
            return Ok(_U)
        case Variable(name):
            return Err(RizNameError()) if name not in env else Ok(env[name])
        case Use():
            return Err(RizNameError()) if "use" not in env else Ok(env["use"])
        case Member(value, name):
            owner = _check(value, env, state)
            if isinstance(owner, Err):
                return owner
            resolved = _resolve(owner.value, state)
            if isinstance(resolved, ModuleType):
                members = dict(resolved.members)
                return Err(RizNameError()) if name not in members else Ok(members[name])
            return _constrain(f"member:{name}", (Ok(owner.value),), state)
        case VariantLiteral(constructor, value):
            if constructor not in _CONSTRUCTORS:
                return Err(RizNameError())
            definition, payload = _CONSTRUCTORS[constructor]
            constructor_arguments: list[RizType] = [
                TypeVariable() for _ in range(definition.parameters)
            ]
            if payload is None:
                if value is not None:
                    return Err(RizTypeError())
            else:
                if value is None:
                    return Err(RizTypeError())
                checked = _check(value, env, state)
                if isinstance(checked, Err):
                    return checked
                constructor_arguments[payload] = checked.value
            return Ok(VariantType(definition, tuple(constructor_arguments)))
        case Match(value, cases):
            checked = _check(value, env, state)
            if isinstance(checked, Err):
                return checked
            constructors = tuple(case.constructor for case in cases)
            if not constructors or constructors[0] not in _CONSTRUCTORS:
                return Err(RizTypeError())
            definition = _CONSTRUCTORS[constructors[0]][0]
            expected = tuple(name for name, _ in definition.constructors)
            if len(constructors) != len(set(constructors)) or set(constructors) != set(expected):
                return Err(RizTypeError())
            variant_arguments = tuple(
                TypeVariable() for _ in range(definition.parameters)
            )
            if not _unify(
                checked.value, VariantType(definition, variant_arguments), state
            ):
                return Err(RizTypeError())

            branches: list[tuple[dict[str, RizType], set[str], RizType]] = []
            payloads = dict(definition.constructors)
            for case in cases:
                frame = dict(env)
                payload = payloads[case.constructor]
                if payload is None:
                    if case.pattern is not None:
                        return Err(RizTypeError())
                    pattern_names: set[str] = set()
                else:
                    if case.pattern is None or not _bind_pattern(
                        case.pattern,
                        _resolve(variant_arguments[payload], state),
                        frame,
                        state,
                    ):
                        return Err(RizTypeError())
                    pattern_names = _pattern_names(case.pattern)
                result = _check(case.body, frame, state)
                if isinstance(result, Err):
                    return result
                branches.append((frame, pattern_names, result.value))

            for variable in list(env):
                first_frame, first_names, _ = branches[0]
                joined_binding = (
                    env[variable]
                    if variable in first_names
                    else first_frame[variable]
                )
                for frame, pattern_names, _ in branches[1:]:
                    branch_type = (
                        env[variable] if variable in pattern_names else frame[variable]
                    )
                    joined = _join_types(joined_binding, branch_type, state)
                    if joined is None:
                        return Err(RizTypeError())
                    joined_binding = joined
                env[variable] = joined_binding
            joined_result = branches[0][2]
            for _, _, branch_result in branches[1:]:
                joined = _join_types(joined_result, branch_result, state)
                if joined is None:
                    return Err(RizTypeError())
                joined_result = joined
            return Ok(joined_result)
        case Function(name, parameter, body):
            local = _State(functions=state.functions)
            input_type = _pattern_type(parameter)
            assert isinstance(input_type, ProductType)
            frame = dict(env)
            if not _bind_pattern(parameter, input_type, frame, local):
                return Err(RizTypeError())
            output_type = TypeVariable()
            frame[name] = FunctionType(input_type, output_type, (), ())
            checked_body = _check(body, frame, local)
            if isinstance(checked_body, Err):
                return checked_body
            if not _unify(output_type, checked_body.value, local) or not _solve(local):
                return Err(RizTypeError())
            normalized_input = _resolve(input_type, local)
            normalized_output = _resolve(output_type, local)
            assert isinstance(normalized_input, ProductType)
            constraints = tuple(_normalize_constraint(c, local) for c in local.constraints)
            # Pure self-recursion leaves a result variable unrelated to either
            # the input or an operation. Preserve the definition, but mark calls
            # as non-returning so evaluation can never recurse accidentally.
            if (
                isinstance(normalized_output, TypeVariable)
                and normalized_output not in _variables_in((normalized_input,), constraints)
            ):
                normalized_output = NEVER_RETURNS
            inferred_variables = _variables_in(
                (normalized_input, normalized_output), constraints
            )
            captured_variables = _variables_in(tuple(env.values()), ())
            variables = tuple(
                variable
                for variable in inferred_variables
                if variable not in captured_variables
            )
            function_type = FunctionType(
                normalized_input, normalized_output, constraints, variables
            )
            env[name] = function_type
            state.functions[id(node)] = function_type
            return Ok(_U)
        case Call(callee, arguments):
            checked = _check(callee, env, state)
            if isinstance(checked, Err):
                return checked
            argument_types: list[RizType] = []
            for argument in arguments:
                argument_type = _check(argument, env, state)
                if isinstance(argument_type, Err):
                    return argument_type
                argument_types.append(argument_type.value)
            argument_product = ProductType(tuple(argument_types))
            function = _resolve(checked.value, state)
            if function is _PV:
                state.constraints.extend(
                    Constraint("python_argument", (item,)) for item in argument_types
                )
                if not _solve(state):
                    return Err(RizTypeError())
                return Ok(ResultType(_PV, _PE))
            if isinstance(function, TypeVariable):
                output = TypeVariable()
                inferred_function = FunctionType(argument_product, output, (), ())
                if not _unify(function, inferred_function, state):
                    return Err(RizTypeError())
                return Ok(output)
            if not isinstance(function, FunctionType):
                return Err(RizTypeError())
            instantiated = _instantiate(function)
            if instantiated.output is NEVER_RETURNS:
                return Err(RizTypeError())
            state.constraints.extend(instantiated.constraints)
            if not _unify(instantiated.input, argument_product, state):
                return Err(RizTypeError())
            if not _solve(state):
                return Err(RizTypeError())
            return Ok(_resolve(instantiated.output, state))
        case Conditional(condition, consequent, alternative):
            condition_type = _check(condition, env, state)
            if isinstance(condition_type, Err):
                return condition_type
            if not _unify(condition_type.value, _B, state):
                return Err(RizTypeError())
            then_env, else_env = dict(env), dict(env)
            then_type = _check(consequent, then_env, state)
            if isinstance(then_type, Err):
                return then_type
            else_type = Ok(_U) if alternative is None else _check(alternative, else_env, state)
            if isinstance(else_type, Err):
                return else_type
            for variable in list(env):
                joined = _join_types(then_env[variable], else_env[variable], state)
                if joined is None:
                    return Err(RizTypeError())
                env[variable] = joined
            if alternative is None:
                return Ok(_U)
            joined = _join_types(then_type.value, else_type.value, state)
            return Err(RizTypeError()) if joined is None else Ok(joined)
        case WhileLoop(condition, body):
            condition_type = _check(condition, env, state)
            if isinstance(condition_type, Err):
                return condition_type
            if not _unify(condition_type.value, _B, state):
                return Err(RizTypeError())
            return _check_loop_body(body, env, state)
        case ForLoop(name, iterable, body):
            iterable_type = _check(iterable, env, state)
            if isinstance(iterable_type, Err):
                return iterable_type
            item = TypeVariable()
            if not _unify(iterable_type.value, IteratorType(item), state):
                return Err(RizTypeError())
            return _check_loop_body(body, env, state, (name, _resolve(item, state)))
        case Block(statements):
            result = _check(statements[0], env, state)
            for statement in statements[1:]:
                if isinstance(result, Err):
                    return result
                result = _check(statement, env, state)
            return result
        case IntLiteral(): return Ok(_I)
        case BoolLiteral(): return Ok(_B)
        case StringLiteral(): return Ok(_S)
        case ProductLiteral(items):
            types: list[RizType] = []
            for item in items:
                checked = _check(item, env, state)
                if isinstance(checked, Err):
                    return checked
                types.append(checked.value)
            return Ok(ProductType(tuple(types)))
        case Negate(operand): return _constrain("negate", (_check(operand, env, state),), state)
        case Add(left, right): return _binary_constraint("add", left, right, env, state)
        case Subtract(left, right): return _binary_constraint("subtract", left, right, env, state)
        case Multiply(left, right): return _binary_constraint("multiply", left, right, env, state)
        case Divide(left, right): return _binary_constraint("divide", left, right, env, state)
        case LessThan(left, right) | GreaterThan(left, right) | LessOrEqual(left, right) | GreaterOrEqual(left, right):
            return _binary_constraint("order", left, right, env, state)
        case Equal(left, right) | NotEqual(left, right): return _binary_constraint("equal", left, right, env, state)
        case Not(operand): return _constrain("not", (_check(operand, env, state),), state)
        case And(left, right) | Or(left, right): return _binary_constraint("and_or", left, right, env, state)


def _check_loop_body(
    body: Expr,
    env: dict[str, RizType],
    state: _State,
    binding: tuple[str, RizType] | None = None,
) -> Result[RizType]:
    trial = dict(env)
    if binding is not None:
        name, value = binding
        trial[name] = value
    checked = _check(body, trial, state)
    if isinstance(checked, Err):
        return checked
    for variable, original in env.items():
        if binding is not None:
            # Each iteration is checked against the same outer types, and the
            # loop can be empty. Rebinding must preserve those types.
            if variable != binding[0] and not _unify(original, trial[variable], state):
                return Err(RizTypeError())
            continue
        joined = _join_types(original, trial[variable], state)
        if joined is None:
            return Err(RizTypeError())
        env[variable] = joined
    return Ok(_U)


def _binary_constraint(operation: str, left: Expr, right: Expr, env: dict[str, RizType], state: _State) -> Result[RizType]:
    return _constrain(operation, (_check(left, env, state), _check(right, env, state)), state)


def _constrain(operation: str, operands: tuple[Result[RizType], ...], state: _State) -> Result[RizType]:
    terms: list[RizType] = []
    for operand in operands:
        if isinstance(operand, Err):
            return operand
        terms.append(operand.value)
    result = TypeVariable()
    state.constraints.append(Constraint(operation, (*terms, result)))
    if not _solve(state):
        return Err(RizTypeError())
    return Ok(_resolve(result, state))


def _pattern_type(pattern: Pattern) -> RizType:
    match pattern:
        case Bind(): return TypeVariable()
        case ProductPattern(items): return ProductType(tuple(_pattern_type(item) for item in items))
        case NamedPattern():
            raise AssertionError("named patterns are not function parameters yet")


def _pattern_names(pattern: Pattern) -> set[str]:
    match pattern:
        case Bind(name):
            return {name}
        case ProductPattern(items):
            collected: set[str] = set()
            for item in items:
                collected.update(_pattern_names(item))
            return collected
        case NamedPattern(names):
            return set(names)


def _bind_pattern(
    pattern: Pattern, value: RizType, env: dict[str, RizType], state: _State
) -> bool:
    match pattern:
        case Bind(name):
            env[name] = value
            return True
        case ProductPattern(items):
            if not isinstance(value, ProductType) or len(items) != len(value.items):
                return False
            return all(
                _bind_pattern(p, t, env, state) for p, t in zip(items, value.items)
            )
        case NamedPattern(names):
            resolved = _resolve(value, state)
            if isinstance(resolved, ModuleType):
                members = dict(resolved.members)
                if any(name not in members for name in names):
                    return False
                env.update((name, members[name]) for name in names)
                return True
            for name in names:
                member = _constrain(f"member:{name}", (Ok(value),), state)
                if isinstance(member, Err):
                    return False
                env[name] = member.value
            return True


def _resolve(value: RizType, state: _State) -> RizType:
    if isinstance(value, TypeVariable) and value in state.substitutions:
        resolved = _resolve(state.substitutions[value], state)
        state.substitutions[value] = resolved
        return resolved
    if isinstance(value, ProductType):
        return ProductType(tuple(_resolve(item, state) for item in value.items))
    if isinstance(value, IteratorType):
        return IteratorType(_resolve(value.item, state))
    if isinstance(value, ModuleType):
        return ModuleType(tuple((name, _resolve(item, state)) for name, item in value.members))
    if isinstance(value, VariantType):
        return VariantType(
            value.definition, tuple(_resolve(argument, state) for argument in value.arguments)
        )
    if isinstance(value, FunctionType):
        input_type = _resolve(value.input, state)
        assert isinstance(input_type, ProductType)
        return FunctionType(
            input_type,
            _resolve(value.output, state),
            tuple(_normalize_constraint(c, state) for c in value.constraints),
            value.variables,
        )
    return value


def _occurs(variable: TypeVariable, value: RizType, state: _State) -> bool:
    value = _resolve(value, state)
    if value is variable: return True
    if isinstance(value, ProductType):
        return any(_occurs(variable, item, state) for item in value.items)
    if isinstance(value, IteratorType):
        return _occurs(variable, value.item, state)
    if isinstance(value, ModuleType):
        return any(_occurs(variable, item, state) for _, item in value.members)
    if isinstance(value, VariantType):
        return any(_occurs(variable, argument, state) for argument in value.arguments)
    if isinstance(value, FunctionType):
        return _occurs(variable, value.input, state) or _occurs(variable, value.output, state)
    return False


def _unify(left: RizType, right: RizType, state: _State) -> bool:
    left, right = _resolve(left, state), _resolve(right, state)
    if left is right: return True
    if isinstance(left, TypeVariable):
        if _occurs(left, right, state): return False
        state.substitutions[left] = right
        return True
    if isinstance(right, TypeVariable): return _unify(right, left, state)
    if isinstance(left, FunctionType) and isinstance(right, FunctionType):
        left_instance = _instantiate(left) if left.variables else left
        right_instance = _instantiate(right) if right.variables else right
        state.constraints.extend(left_instance.constraints)
        state.constraints.extend(right_instance.constraints)
        return _unify(left_instance.input, right_instance.input, state) and _unify(
            left_instance.output, right_instance.output, state
        )
    if isinstance(left, ProductType) and isinstance(right, ProductType):
        return len(left.items) == len(right.items) and all(_unify(a, b, state) for a, b in zip(left.items, right.items))
    if isinstance(left, IteratorType) and isinstance(right, IteratorType):
        return _unify(left.item, right.item, state)
    if isinstance(left, ModuleType) and isinstance(right, ModuleType):
        return (
            tuple(name for name, _ in left.members) == tuple(name for name, _ in right.members)
            and all(
                _unify(a, b, state)
                for (_, a), (_, b) in zip(left.members, right.members)
            )
        )
    if isinstance(left, VariantType) and isinstance(right, VariantType):
        return (
            left.definition is right.definition
            and len(left.arguments) == len(right.arguments)
            and all(
                _unify(a, b, state)
                for a, b in zip(left.arguments, right.arguments)
            )
        )
    return left is right


def _trial(constraint: Constraint, signature: tuple[RizType, ...], state: _State) -> _State | None:
    trial = _State(dict(state.substitutions), list(state.constraints))
    return trial if all(_unify(term, expected, trial) for term, expected in zip(constraint.terms, signature)) else None


def _solve(state: _State) -> bool:
    changed = True
    while changed:
        changed = False
        for constraint in state.constraints:
            viable = [
                trial
                for signature in _SIGNATURES.get(constraint.operation, ())
                if (trial := _trial(constraint, signature, state)) is not None
            ]
            if not viable: return False
            for variable in _variables_in(constraint.terms, ()):
                resolutions = [_resolve(variable, trial) for trial in viable]
                first = resolutions[0]
                if all(_same_type(first, other) for other in resolutions[1:]):
                    before = _resolve(variable, state)
                    if not _unify(variable, first, state): return False
                    if not _same_type(before, _resolve(variable, state)): changed = True
    return True


def _same_type(left: RizType, right: RizType) -> bool:
    if left is right: return True
    if isinstance(left, ProductType) and isinstance(right, ProductType):
        return len(left.items) == len(right.items) and all(
            _same_type(a, b) for a, b in zip(left.items, right.items)
        )
    if isinstance(left, IteratorType) and isinstance(right, IteratorType):
        return _same_type(left.item, right.item)
    if isinstance(left, ModuleType) and isinstance(right, ModuleType):
        return (
            tuple(name for name, _ in left.members) == tuple(name for name, _ in right.members)
            and all(
                _same_type(a, b)
                for (_, a), (_, b) in zip(left.members, right.members)
            )
        )
    if isinstance(left, VariantType) and isinstance(right, VariantType):
        return (
            left.definition is right.definition
            and len(left.arguments) == len(right.arguments)
            and all(
                _same_type(a, b)
                for a, b in zip(left.arguments, right.arguments)
            )
        )
    if isinstance(left, FunctionType) and isinstance(right, FunctionType):
        return (
            _same_type(left.input, right.input)
            and _same_type(left.output, right.output)
            and len(left.constraints) == len(right.constraints)
            and all(
                a.operation == b.operation
                and len(a.terms) == len(b.terms)
                and all(_same_type(x, y) for x, y in zip(a.terms, b.terms))
                for a, b in zip(left.constraints, right.constraints)
            )
        )
    return False


def _join_types(left: RizType, right: RizType, state: _State) -> RizType | None:
    left, right = _resolve(left, state), _resolve(right, state)
    if (left is _I and right is _R) or (left is _R and right is _I): return _R
    if isinstance(left, ProductType) and isinstance(right, ProductType):
        if len(left.items) != len(right.items): return None
        items: list[RizType] = []
        for a, b in zip(left.items, right.items):
            joined = _join_types(a, b, state)
            if joined is None: return None
            items.append(joined)
        return ProductType(tuple(items))
    return _resolve(left, state) if _unify(left, right, state) else None


def _normalize_constraint(constraint: Constraint, state: _State) -> Constraint:
    return Constraint(constraint.operation, tuple(_resolve(t, state) for t in constraint.terms))


def _collect_variables(value: RizType, found: list[TypeVariable]) -> None:
    if isinstance(value, TypeVariable):
        if value not in found: found.append(value)
    elif isinstance(value, ProductType):
        for item in value.items: _collect_variables(item, found)
    elif isinstance(value, IteratorType):
        _collect_variables(value.item, found)
    elif isinstance(value, ModuleType):
        for _, item in value.members: _collect_variables(item, found)
    elif isinstance(value, VariantType):
        for argument in value.arguments:
            _collect_variables(argument, found)
    elif isinstance(value, FunctionType):
        nested: list[TypeVariable] = []
        _collect_variables(value.input, nested)
        _collect_variables(value.output, nested)
        for constraint in value.constraints:
            for term in constraint.terms: _collect_variables(term, nested)
        for variable in nested:
            if variable not in value.variables and variable not in found:
                found.append(variable)


def _variables_in(values: tuple[RizType, ...], constraints: tuple[Constraint, ...]) -> tuple[TypeVariable, ...]:
    found: list[TypeVariable] = []
    for value in values: _collect_variables(value, found)
    for constraint in constraints:
        for term in constraint.terms: _collect_variables(term, found)
    return tuple(found)


def _replace(value: RizType, replacements: dict[TypeVariable, TypeVariable]) -> RizType:
    if isinstance(value, TypeVariable): return replacements.get(value, value)
    if isinstance(value, ProductType): return ProductType(tuple(_replace(item, replacements) for item in value.items))
    if isinstance(value, IteratorType):
        return IteratorType(_replace(value.item, replacements))
    if isinstance(value, ModuleType):
        return ModuleType(tuple((name, _replace(item, replacements)) for name, item in value.members))
    if isinstance(value, VariantType):
        return VariantType(
            value.definition,
            tuple(_replace(argument, replacements) for argument in value.arguments),
        )
    if isinstance(value, FunctionType):
        input_type = _replace(value.input, replacements)
        assert isinstance(input_type, ProductType)
        return FunctionType(
            input_type,
            _replace(value.output, replacements),
            tuple(Constraint(c.operation, tuple(_replace(t, replacements) for t in c.terms)) for c in value.constraints),
            tuple(replacements.get(v, v) for v in value.variables),
        )
    return value


def _instantiate(function: FunctionType) -> FunctionType:
    replacements = {variable: TypeVariable() for variable in function.variables}
    input_type = _replace(function.input, replacements)
    assert isinstance(input_type, ProductType)
    constraints = tuple(Constraint(c.operation, tuple(_replace(t, replacements) for t in c.terms)) for c in function.constraints)
    return FunctionType(input_type, _replace(function.output, replacements), constraints, tuple(replacements.values()))
