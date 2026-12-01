import 'package:flutter/foundation.dart';
import 'package:mapa_adoleser/data/services/favorite_service.dart';
import 'package:mapa_adoleser/domain/models/favorite_model.dart';

class FavoriteProvider extends ChangeNotifier {
  final FavoriteService _service = FavoriteService();

  List<FavoriteModel> _favorites = [];
  bool _isLoading = false;
  String? _error;

  List<FavoriteModel> get favorites => List.unmodifiable(_favorites);
  bool get isLoading => _isLoading;
  String? get error => _error;

  bool isFavorite(String activityId) =>
      _favorites.any((favorite) => favorite.activity.id == activityId);

  Future<void> loadFavorites(String accessToken) async {
    _isLoading = true;
    _error = null;
    notifyListeners();

    try {
      _favorites = await _service.getFavorites(accessToken);
    } catch (error) {
      _error = error.toString();
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<bool> toggleFavorite(String activityId, String accessToken) async {
    _error = null;

    try {
      final existing = _favorites.where(
        (favorite) => favorite.activity.id == activityId,
      );

      if (existing.isNotEmpty) {
        await _service.removeFavorite(existing.first.id, accessToken);
        _favorites.removeWhere((favorite) => favorite.activity.id == activityId);
      } else {
        final favorite = await _service.addFavorite(activityId, accessToken);
        _favorites.insert(0, favorite);
      }

      notifyListeners();
      return true;
    } catch (error) {
      _error = error.toString();
      notifyListeners();
      return false;
    }
  }

  Future<void> removeFavorite(int favoriteId, String accessToken) async {
    try {
      await _service.removeFavorite(favoriteId, accessToken);
      _favorites.removeWhere((favorite) => favorite.id == favoriteId);
      notifyListeners();
    } catch (error) {
      _error = error.toString();
      notifyListeners();
    }
  }
}
