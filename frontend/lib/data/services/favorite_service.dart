import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:mapa_adoleser/core/api_constants.dart';
import 'package:mapa_adoleser/domain/models/favorite_model.dart';

class FavoriteService {
  Future<List<FavoriteModel>> getFavorites(String accessToken) async {
    final response = await http.get(
      Uri.parse(ApiConstants.favorites),
      headers: _headers(accessToken),
    );

    if (response.statusCode != 200) {
      throw Exception('Não foi possível carregar os favoritos.');
    }

    final body = jsonDecode(response.body) as List<dynamic>;
    return body
        .map((item) => FavoriteModel.fromJson(item as Map<String, dynamic>))
        .toList();
  }

  Future<FavoriteModel> addFavorite(String activityId, String accessToken) async {
    final response = await http.post(
      Uri.parse(ApiConstants.favorites),
      headers: {..._headers(accessToken), 'Content-Type': 'application/json'},
      body: jsonEncode({'activity_id': activityId}),
    );

    if (response.statusCode != 201) {
      throw Exception('Não foi possível adicionar aos favoritos.');
    }

    return FavoriteModel.fromJson(jsonDecode(response.body));
  }

  Future<void> removeFavorite(int favoriteId, String accessToken) async {
    final response = await http.delete(
      Uri.parse('${ApiConstants.favorites}$favoriteId/'),
      headers: _headers(accessToken),
    );

    if (response.statusCode != 204) {
      throw Exception('Não foi possível remover dos favoritos.');
    }
  }

  Map<String, String> _headers(String token) => {
        'Accept': 'application/json',
        'Authorization': 'Bearer $token',
      };
}
