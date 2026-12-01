from src.experiment_service import PlayerAsset, choose_experience


def test_treatment_player_gets_event_rules_and_moderation_queue() -> None:
    asset = PlayerAsset(player_id="player-17", asset_id="crystal_sword")

    result = choose_experience("treatment", asset)

    assert result.variant == "treatment"
    assert result.event.ruleset == "festival_rules"
    assert result.moderation == (result.moderation[0],)
    assert result.moderation[0].asset_id == "crystal_sword"
    assert result.moderation[0].queue == "priority-moderation"

