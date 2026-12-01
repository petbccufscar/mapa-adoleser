import 'package:mapa_adoleser/domain/responses/activity_response_model.dart';

class FavoriteModel {
  final int id;
  final ActivityResponseModel activity;

  const FavoriteModel({required this.id, required this.activity});

  factory FavoriteModel.fromJson(Map<String, dynamic> json) {
    return FavoriteModel(
      id: json['id'] as int,
      activity: ActivityResponseModel.fromJson(
        Map<String, dynamic>.from(json['activity'] as Map),
      ),
    );
  }
}
