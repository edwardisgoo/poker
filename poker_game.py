import random
import sys
import itertools
from abc import ABC, abstractmethod
from typing import List, Dict, Tuple, Optional
import pygame
from pygame.locals import *
import os
import math

# ========== PYGAME SETUP ==========
pygame.init()
SCREEN_WIDTH = 1000
SCREEN_HEIGHT = 700
CARD_WIDTH = 70  # Reduced from 80 for better fit
CARD_HEIGHT = 105  # Reduced from 120 for better fit

GREEN = (0, 100, 0)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
BLUE = (0, 0, 255)
GOLD = (255, 215, 0)
GRAY = (180, 180, 180)

screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Poker Simulator — Enhanced")

font_small = pygame.font.SysFont('Arial', 16)
font_medium = pygame.font.SysFont('Arial', 20)
font_large = pygame.font.SysFont('Arial', 24)

# ========== CARD / DECK ==========
RANKS = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
SUITS = ['♥', '♦', '♠', '♣']
RANK_VALUE = {r: i for i, r in enumerate(RANKS, start=2)}  # 2..14

# ========== IMAGE LOADER ==========
ASSET_DIR = os.path.join(os.path.dirname(__file__), "assets", "poker_cards")

CARD_IMAGES: Dict[Tuple[str, str], pygame.Surface] = {}
CARD_BACK: Optional[pygame.Surface] = None

SUIT_SYMBOL_TO_NAME = {
    '♥': 'hearts',
    '♦': 'diamonds',
    '♠': 'spades',
    '♣': 'clubs'
}

RANK_TO_NAME = {
    'A': 'ace',
    'K': 'king',
    'Q': 'queen',
    'J': 'jack',
    '10': '10',
    '9': '9',
    '8': '8',
    '7': '7',
    '6': '6',
    '5': '5',
    '4': '4',
    '3': '3',
    '2': '2'
}

def load_card_images(card_w: int, card_h: int):
    """Load all card PNGs into CARD_IMAGES and optional back image."""
    global CARD_IMAGES, CARD_BACK
    CARD_IMAGES.clear()

    for suit in SUIT_SYMBOL_TO_NAME:
        for rank in RANK_TO_NAME:
            fname = f"{RANK_TO_NAME[rank]}_of_{SUIT_SYMBOL_TO_NAME[suit]}.png"
            path = os.path.join(ASSET_DIR, fname)
            if os.path.exists(path):
                img = pygame.image.load(path).convert_alpha()
                img = pygame.transform.smoothscale(img, (card_w, card_h))
                CARD_IMAGES[(suit, rank)] = img

    back_path = os.path.join(ASSET_DIR, "back.png")
    if os.path.exists(back_path):
        CARD_BACK = pygame.image.load(back_path).convert_alpha()
        CARD_BACK = pygame.transform.smoothscale(CARD_BACK, (card_w, card_h))
    else:
        CARD_BACK = None

# Load once at startup
load_card_images(CARD_WIDTH, CARD_HEIGHT)

# ========== CARD AND DECK CLASSES ==========

class Card:
    def __init__(self, suit: str, rank: str):
        self.suit = suit  # '♥', '♦', '♠', '♣'
        self.rank = rank  # '2'..'10','J','Q','K','A'
        self.image = self._load_image()

    def _load_image(self) -> pygame.Surface:
        # Try to use the preloaded PNG from CARD_IMAGES
        img = CARD_IMAGES.get((self.suit, self.rank))
        if img is not None:
            return img

        # Fallback: draw a simple rectangle with rank/suit
        surf = pygame.Surface((CARD_WIDTH, CARD_HEIGHT), pygame.SRCALPHA)
        surf.fill(WHITE)
        pygame.draw.rect(surf, BLACK, (0, 0, CARD_WIDTH, CARD_HEIGHT), 2)
        color = RED if self.suit in ['♥', '♦'] else BLACK
        rank_text = font_medium.render(self.rank, True, color)
        suit_text = font_medium.render(self.suit, True, color)
        surf.blit(rank_text, (5, 5))
        surf.blit(suit_text, (CARD_WIDTH - 20, CARD_HEIGHT - 25))
        return surf

    def __str__(self):
        return f"{self.rank}{self.suit}"

    def __repr__(self):
        return self.__str__()

    def value(self) -> int:
        return RANK_VALUE[self.rank]

class Deck:
    def __init__(self):
        self.cards: List[Card] = []
        self.reset()

    def reset(self):
        self.cards = [Card(s, r) for s in SUITS for r in RANKS]
        random.shuffle(self.cards)

    def deal(self) -> Optional[Card]:
        return self.cards.pop() if self.cards else None

# ========== HAND EVALUATION ==========
# Returns a comparable tuple: (category, tiebreakers...)
# Higher tuple = stronger hand.
# Categories:
# 8 Straight Flush
# 7 Four of a Kind
# 6 Full House
# 5 Flush
# 4 Straight
# 3 Three of a Kind
# 2 Two Pair
# 1 One Pair
# 0 High Card
def evaluate_5(cards: List[Card]) -> Tuple:
    values = sorted([c.value() for c in cards], reverse=True)
    suits = [c.suit for c in cards]
    ranks = [c.value() for c in cards]
    rank_counts: Dict[int, int] = {}
    for v in ranks:
        rank_counts[v] = rank_counts.get(v, 0) + 1

    is_flush = len(set(suits)) == 1

    # Straight check (handle A-5 wheel)
    sorted_unique = sorted(set(values), reverse=True)
    def straight_high(vals):
        # Returns high card of straight, or None
        if len(vals) < 5:
            return None
        for i in range(len(vals) - 4):
            window = vals[i:i+5]
            if window[0] - window[4] == 4 and len(set(window)) == 5:
                return window[0]
        # A-5
        if set([14, 5, 4, 3, 2]).issubset(set(values)):
            return 5
        return None

    straight_top = straight_high(sorted_unique)

    if is_flush and straight_top:
        return (8, straight_top)

    # Group by counts
    counts = sorted(((cnt, val) for val, cnt in rank_counts.items()), reverse=True)
    # counts sorted by (count desc, rank desc)

    if counts[0][0] == 4:
        # Four of a kind
        four_val = counts[0][1]
        kicker = max([v for v in values if v != four_val])
        return (7, four_val, kicker)

    if counts[0][0] == 3 and counts[1][0] >= 2:
        # Full house (3 + 2 or 3 + 3)
        trips_val = counts[0][1]
        pair_val = counts[1][1]
        return (6, trips_val, pair_val)

    if is_flush:
        return (5, *values)

    if straight_top:
        return (4, straight_top)

    if counts[0][0] == 3:
        trips_val = counts[0][1]
        kickers = sorted([v for v in values if v != trips_val], reverse=True)[:2]
        return (3, trips_val, *kickers)

    if counts[0][0] == 2 and counts[1][0] == 2:
        pair_high = max(counts[0][1], counts[1][1])
        pair_low = min(counts[0][1], counts[1][1])
        kicker = max([v for v in values if v != pair_high and v != pair_low])
        return (2, pair_high, pair_low, kicker)

    if counts[0][0] == 2:
        pair_val = counts[0][1]
        kickers = sorted([v for v in values if v != pair_val], reverse=True)[:3]
        return (1, pair_val, *kickers)

    return (0, *values)

def best_7(cards7: List[Card]) -> Tuple:
    best = None
    for combo in itertools.combinations(cards7, 5):
        rank = evaluate_5(list(combo))
        if best is None or rank > best:
            best = rank
    return best

# ========== PLAYERS ==========
class Player(ABC):
    def __init__(self, name: str, chips: int = 1000):
        self.name = name
        self.chips = chips
        self.hand: List[Card] = []
        self.current_bet = 0  # current street
        self.total_bet = 0    # total this hand (for side pots)
        self.folded = False
        self.all_in = False
        self.pos = (0, 0)
        self.last_action = ""

    def receive_card(self, card: Card):
        self.hand.append(card)

    def reset_hand(self):
        self.hand = []
        self.current_bet = 0
        self.total_bet = 0
        self.folded = False
        self.all_in = False
        self.last_action = ""

    @abstractmethod
    def decide_action(self, game_state: Dict) -> Tuple[str, Optional[int]]:
        pass

    def draw(self, screen):
        # Name, chips
        name_text = font_medium.render(f"{self.name}: ${self.chips}", True, WHITE)
        screen.blit(name_text, (self.pos[0], self.pos[1]))

        # Bet
        if self.current_bet > 0:
            bet_text = font_small.render(f"Bet: ${self.current_bet}", True, GOLD)
            screen.blit(bet_text, (self.pos[0], self.pos[1] + 22))

        # Status
        status = ""
        if self.folded:
            status = "FOLDED"
        elif self.all_in:
            status = "ALL IN"

        if status:
            status_text = font_small.render(status, True, RED)
            screen.blit(status_text, (self.pos[0], self.pos[1] + 40))

        # Last action
        if self.last_action:
            la_text = font_small.render(self.last_action, True, WHITE)
            screen.blit(la_text, (self.pos[0], self.pos[1] + 58))

        # Cards (show only human's; show AIs face-down until showdown could be added; for simplicity show all)
        for i, card in enumerate(self.hand):
            card_pos = (self.pos[0] + i * (CARD_WIDTH + 5), self.pos[1] + 70)
            screen.blit(card.image, card_pos)

class HumanPlayer(Player):
    def __init__(self, name: str, chips: int = 1000):
        super().__init__(name, chips)
        self.buttons = []
        self.raise_increment = 50  # fixed raise step for simplicity

    def create_buttons(self, can_check: bool, can_call: bool, can_raise: bool, can_allin: bool):
        self.buttons = []
        actions = []
        if not self.folded and not self.all_in:
            actions.append(('Fold', GRAY))
            if can_check:
                actions.append(('Check', BLUE))
            if can_call:
                actions.append(('Call', BLUE))
            if can_raise:
                actions.append(('Raise', BLUE))
            if can_allin:
                actions.append(('All In', RED))

        # Layout
        x0 = 300
        y0 = 600
        for i, (label, color) in enumerate(actions):
            btn_rect = pygame.Rect(x0 + i * 120, y0, 110, 40)
            self.buttons.append((btn_rect, label, color))

    def get_min_raise_to(self, current_bet: int, min_raise: int) -> int:
        # raise "to" amount = current_bet + min_raise
        return current_bet + min_raise

    def decide_action(self, game_state: Dict) -> Tuple[str, Optional[int]]:
        to_call = max(0, game_state['current_bet'] - self.current_bet)
        can_check = to_call == 0
        can_call = (to_call > 0 and self.chips > 0)
        can_raise = (self.chips > to_call)  # at least call + some raise
        can_allin = self.chips > 0

        self.create_buttons(can_check, can_call, can_raise, can_allin)
        waiting = True
        action = None
        amount = None

        # Tooltip
        info1 = font_small.render(
            f"To call: ${to_call} | Current bet: ${game_state['current_bet']} | Min raise: +${game_state['min_raise']}",
            True, WHITE
        )

        while waiting:
            for event in pygame.event.get():
                if event.type == QUIT:
                    pygame.quit()
                    sys.exit()
                elif event.type == MOUSEBUTTONDOWN:
                    for btn_rect, label, _ in self.buttons:
                        if btn_rect.collidepoint(event.pos):
                            if label == 'Fold':
                                action = 'fold'
                            elif label == 'Check':
                                action = 'check'
                            elif label == 'Call':
                                action = 'call'
                            elif label == 'Raise':
                                action = 'raise'
                                # Fixed step: raise to current_bet + min_raise or +increment
                                desired = game_state['current_bet'] + max(game_state['min_raise'], self.raise_increment)
                                # Cap to all-in if not enough
                                desired = min(self.current_bet + self.chips, desired)
                                amount = desired
                            elif label == 'All In':
                                action = 'all_in'
                            waiting = False

            # Draw buttons
            # Clear action row
            pygame.draw.rect(screen, GREEN, (0, 585, SCREEN_WIDTH, 115))
            screen.blit(info1, (20, 590))
            for btn_rect, label, color in self.buttons:
                pygame.draw.rect(screen, color, btn_rect)
                btn_text = font_small.render(label, True, WHITE)
                screen.blit(btn_text, (btn_rect.x + 15, btn_rect.y + 10))

            pygame.display.flip()

        return action, amount

class TightAggressiveAI(Player):
    # Uses current hand strength to choose action
    def decide_action(self, game_state: Dict) -> Tuple[str, Optional[int]]:
        if self.folded or self.all_in:
            return ('check', None)

        to_call = max(0, game_state['current_bet'] - self.current_bet)
        min_raise_to = game_state['current_bet'] + game_state['min_raise']

        # Estimate strength using evaluator (deterministic, no MC)
        my_cards = self.hand + game_state['community_cards']
        if len(my_cards) >= 5:
            strength_tuple = best_7(my_cards) if len(my_cards) >= 7 else max(
                evaluate_5(list(c)) for c in itertools.combinations(my_cards, 5)
            )
            # crude scalar: category weight + tiny rank normalization
            strength = strength_tuple[0] / 8.0
        else:
            # Preflop heuristic: use high-card values
            v = sorted([c.value() for c in self.hand], reverse=True)
            strength = (v[0] + v[1]/14.0) / 14.0 * 0.5  # scaled down

        # Aggression knobs
        if self.chips <= to_call:
            # short stack: shove or fold depending on "strength"
            if strength > 0.45:
                return ('all_in', None)
            else:
                return ('fold', None) if to_call > 0 else ('check', None)

        # Decision thresholds adjust with to_call pressure
        if to_call == 0:
            if strength > 0.75 and self.chips > game_state['min_raise']:
                # raise
                target_to = min(self.current_bet + self.chips, min_raise_to)
                return ('raise', target_to)
            else:
                return ('check', None)
        else:
            if strength > 0.7:
                # raise over call
                target_to = min(self.current_bet + self.chips, min_raise_to)
                return ('raise', target_to)
            elif strength > 0.45:
                return ('call', None)
            else:
                return ('fold', None)

# ========== GAME ENGINE ==========
class PokerGame:
    def __init__(self):
        self.players: List[Player] = [
            HumanPlayer("You"),
            TightAggressiveAI("TightAI"),
            TightAggressiveAI("LooseAI"),
            TightAggressiveAI("ConservativeAI"),
            TightAggressiveAI("BlufferAI")
        ]
        # Positions
        self.players[0].pos = (400, 500)  # Human at bottom
        self.players[1].pos = (80, 250)   # Left
        self.players[2].pos = (270, 30)  # Top Left
        self.players[3].pos = (780, 250)  # Right
        self.players[4].pos = (530, 30)  # Top Right

        self.deck = Deck()
        self.community_cards: List[Card] = []
        self.pot = 0
        self.current_bet = 0
        self.min_raise = 20  # min raise size baseline (starts as big blind)
        self.small_blind = 10
        self.big_blind = 20

        self.dealer_pos = 0
        self.current_player = 0
        self.last_info = ""  # e.g., "You won pot of $X"
        self.last_winners: List[str] = []
        self.game_over_delay = 2500

    # ---------- Round Lifecycle ----------
    def reset_round(self):
        self.deck.reset()
        self.community_cards = []
        self.pot = 0
        self.current_bet = 0
        self.min_raise = self.big_blind
        self.last_info = ""
        self.last_winners = []
        for p in self.players:
            p.reset_hand()

    def deal_hole_cards(self):
        for _ in range(2):
            for player in self.players:
                c = self.deck.deal()
                if c:
                    player.receive_card(c)

    def post_blinds(self):
        sb_pos = (self.dealer_pos + 1) % len(self.players)
        bb_pos = (self.dealer_pos + 2) % len(self.players)
        sb = self.players[sb_pos]
        bb = self.players[bb_pos]

        sb_post = min(self.small_blind, sb.chips)
        sb.chips -= sb_post
        sb.current_bet = sb_post
        sb.total_bet += sb_post
        sb.last_action = f"Posted SB ${sb_post}"

        bb_post = min(self.big_blind, bb.chips)
        bb.chips -= bb_post
        bb.current_bet = bb_post
        bb.total_bet += bb_post
        bb.last_action = f"Posted BB ${bb_post}"

        self.current_bet = max(sb_post, bb_post)
        self.pot = sb_post + bb_post

    def take_bets(self, start_pos: int):
        # Betting goes until no changes in a full loop
        # Active = not folded & not all-in
        acted_without_change = 0
        num_players = len(self.players)
        last_raiser_idx = None

        while True:
            action_happened = False
            for i in range(num_players):
                idx = (start_pos + i) % num_players
                player = self.players[idx]
                if player.folded or player.all_in:
                    continue

                # If everyone else folded, stop
                if self.num_active_players() <= 1:
                    return

                self.current_player = idx
                self.draw_game()

                to_call = max(0, self.current_bet - player.current_bet)
                can_check = (to_call == 0)
                game_state = {
                    'community_cards': self.community_cards,
                    'current_bet': self.current_bet,
                    'pot': self.pot,
                    'min_raise': self.min_raise
                }

                action, amount_to = player.decide_action(game_state)

                if action == 'fold':
                    player.folded = True
                    player.last_action = "FOLDED"
                    action_happened = True

                elif action == 'check':
                    if to_call == 0:
                        player.last_action = "CHECK"
                    else:
                        # illegal check -> treated as call if possible
                        self.do_call(player, to_call)
                        player.last_action = f"CALL ${to_call}"
                        action_happened = True

                elif action == 'call':
                    if to_call > 0:
                        self.do_call(player, to_call)
                        player.last_action = f"CALL ${min(to_call, player.current_bet)}"  # display ok
                        action_happened = True
                    else:
                        player.last_action = "CHECK"

                elif action == 'raise':
                    # amount_to = total bet target (raise-to)
                    # Enforce min-raise (unless all-in insufficient)
                    if amount_to is None:
                        amount_to = self.current_bet + self.min_raise
                    self.do_raise_to(player, amount_to)
                    player.last_action = f"RAISE to ${player.current_bet}"
                    last_raiser_idx = idx
                    action_happened = True

                elif action == 'all_in':
                    self.do_all_in(player)
                    player.last_action = f"ALL-IN ${player.current_bet}"
                    if player.current_bet > self.current_bet:
                        # New raise amount; set min raise based on difference to previous
                        raise_diff = player.current_bet - self.current_bet
                        self.min_raise = max(self.min_raise, raise_diff)
                        self.current_bet = player.current_bet
                        last_raiser_idx = idx
                    action_happened = True

                # Update screen after each action
                self.draw_game()

                # If only one player left, done
                if self.num_active_players() <= 1:
                    return

            if not action_happened:
                # Everyone checked/called; betting round ends
                break

    def do_call(self, player: Player, to_call: int):
        call_amt = min(to_call, player.chips)
        player.chips -= call_amt
        player.current_bet += call_amt
        player.total_bet += call_amt
        self.pot += call_amt
        if player.chips == 0:
            player.all_in = True

    def do_raise_to(self, player: Player, raise_to_amount: int):
        # raise_to_amount = player's intended total bet on street
        to_add = raise_to_amount - player.current_bet
        to_add = max(to_add, 0)
        to_add = min(to_add, player.chips)
        if to_add == 0:
            return
        prev_current_bet = self.current_bet
        player.chips -= to_add
        player.current_bet += to_add
        player.total_bet += to_add
        self.pot += to_add

        # Update current bet & min raise if this is a valid raise
        if player.current_bet > prev_current_bet:
            raise_diff = player.current_bet - prev_current_bet
            self.min_raise = max(self.min_raise, raise_diff)
            self.current_bet = player.current_bet

        if player.chips == 0:
            player.all_in = True

    def do_all_in(self, player: Player):
        to_add = player.chips
        player.chips = 0
        player.current_bet += to_add
        player.total_bet += to_add
        self.pot += to_add
        player.all_in = True

    def reset_street_bets(self):
        self.current_bet = 0
        self.min_raise = self.big_blind  # keep a baseline
        for p in self.players:
            p.current_bet = 0
            # keep total_bet for side pots

    def deal_flop(self):
        self.deck.deal()  # burn
        for _ in range(3):
            c = self.deck.deal()
            if c:
                self.community_cards.append(c)

    def deal_turn_or_river(self):
        self.deck.deal()  # burn
        c = self.deck.deal()
        if c:
            self.community_cards.append(c)

    def num_active_players(self) -> int:
        return sum(1 for p in self.players if not p.folded)

    # ---------- Side Pots & Showdown ----------
    def build_side_pots(self) -> List[Tuple[int, List[Player]]]:
        """
        Returns list of (pot_amount, eligible_players).
        Uses players' total_bet and folded/all_in state.
        """
        contributors = {p: p.total_bet for p in self.players if p.total_bet > 0}
        if not contributors:
            return []

        # unique levels
        levels = sorted(set(contributors.values()))
        pots = []
        prev = 0
        remaining_players = set(contributors.keys())
        # Build from smallest contribution up
        for lvl in levels:
            # players with >= lvl are in this pot segment
            eligible = [p for p in remaining_players if contributors[p] >= lvl]
            if not eligible:
                continue
            width = lvl - prev
            if width <= 0:
                continue
            pot_amt = width * len(eligible)
            pots.append([pot_amt, eligible.copy()])
            prev = lvl
            # Players with contribution == lvl remain for future segments, because higher levels may still include them if they also had higher contribs? Actually by definition, higher lvl > current lvl, only those whose contrib >= next lvl will appear later; we keep eligible set unchanged for now.
        # Merge folded out of eligible (folded players cannot win but their money stays in)
        for pot in pots:
            pot[1] = [p for p in pot[1] if not p.folded]

        # Because we constructed segments, total of pots equals sum(total_bet)
        # Now return as tuples
        return [(amt, elig) for amt, elig in pots if amt > 0 and len(elig) > 0]

    def showdown_and_award(self):
        active = [p for p in self.players if not p.folded]
        if len(active) == 1:
            # No showdown needed; single player wins entire pot
            winner = active[0]
            winner.chips += self.pot
            self.last_info = f"{winner.name} wins ${self.pot} (all others folded)"
            self.last_winners = [winner.name]
            self.pot = 0
            return

        # Build side pots based on total_bet
        pots = self.build_side_pots()
        if not pots:
            # Safeguard: no contributors? award nothing
            self.last_info = "No valid pots to award."
            return

        winners_summary = []
        for pot_amt, elig in pots:
            if not elig:
                continue
            # Determine best hand among elig
            best_rank = None
            best_players = []
            for p in elig:
                rank = best_7(p.hand + self.community_cards)
                if best_rank is None or rank > best_rank:
                    best_rank = rank
                    best_players = [p]
                elif rank == best_rank:
                    best_players.append(p)
            # Split pot
            share = pot_amt // len(best_players)
            remainder = pot_amt % len(best_players)
            for i, p in enumerate(best_players):
                p.chips += share + (1 if i < remainder else 0)
            winners_summary.append((pot_amt, [p.name for p in best_players]))

        if winners_summary:
            parts = [f"${amt} → {', '.join(names)}" for amt, names in winners_summary]
            self.last_info = "Side pots awarded: " + " | ".join(parts)
            # gather unique names in order
            seen = set()
            ordered = []
            for _, names in winners_summary:
                for n in names:
                    if n not in seen:
                        seen.add(n)
                        ordered.append(n)
            self.last_winners = ordered
        self.pot = 0

    # ---------- Drawing ----------
    def draw_game(self):
        screen.fill(GREEN)

        # Community cards
        if self.community_cards:
            community_x = SCREEN_WIDTH // 2 - (len(self.community_cards) * (CARD_WIDTH + 5)) // 2
            for i, card in enumerate(self.community_cards):
                screen.blit(card.image, (community_x + i * (CARD_WIDTH + 5), 250))

        # Pot and bet info
        pot_text = font_large.render(f"Pot: ${self.pot}", True, GOLD)
        screen.blit(pot_text, (SCREEN_WIDTH // 2 - 70, 200))

        bet_text = font_medium.render(f"Current bet: ${self.current_bet}  |  Min raise: ${self.min_raise}", True, WHITE)
        screen.blit(bet_text, (SCREEN_WIDTH // 2 - 140, 230))

        # Dealer button
        dealer_x = self.players[self.dealer_pos].pos[0] - 20
        dealer_y = self.players[self.dealer_pos].pos[1] - 20
        pygame.draw.circle(screen, WHITE, (dealer_x, dealer_y), 10)

        # Highlight current player
        if 0 <= self.current_player < len(self.players):
            current = self.players[self.current_player]
            pygame.draw.rect(screen, RED, (current.pos[0] - 5, current.pos[1] - 5,
                                           CARD_WIDTH * 2 + 15, 150), 2)

        # Players
        for player in self.players:
            player.draw(screen)

        # Last info / winners
        if self.last_info:
            info = font_medium.render(self.last_info, True, WHITE)
            screen.blit(info, (20, 560))

        pygame.display.flip()

    # ---------- One Full Round ----------
    def play_round(self):
        # Setup
        self.reset_round()
        self.deal_hole_cards()
        self.post_blinds()

        # Preflop betting (start with player after BB)
        start_pos = (self.dealer_pos + 3) % len(self.players)
        self.take_bets(start_pos)

        if self.num_active_players() > 1:
            # Flop
            self.reset_street_bets()
            self.deal_flop()
            # First to act is left of dealer
            start_pos = (self.dealer_pos + 1) % len(self.players)
            self.draw_game()
            self.take_bets(start_pos)

        if self.num_active_players() > 1:
            # Turn
            self.reset_street_bets()
            self.deal_turn_or_river()
            self.draw_game()
            self.take_bets(start_pos)

        if self.num_active_players() > 1:
            # River
            self.reset_street_bets()
            self.deal_turn_or_river()
            self.draw_game()
            self.take_bets(start_pos)

        # Showdown / awards
        self.showdown_and_award()
        self.draw_game()
        pygame.time.delay(self.game_over_delay)

        # Rotate dealer
        self.dealer_pos = (self.dealer_pos + 1) % len(self.players)

# ========== MAIN LOOP ==========
def main():
    game = PokerGame()
    clock = pygame.time.Clock()
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == QUIT:
                running = False

        game.play_round()
        clock.tick(30)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
