class FoodOption {
  final String categoryKey; // cheapest, best_rated, fastest, best_value
  final String label;
  final String restaurantName;
  final String app;
  final String location;
  final String itemName;
  final String category;
  final bool veg;
  final double price;
  final int quantity;
  final double subtotal;
  final double deliveryFee;
  final double taxPercent;
  final double tax;
  final double discount;
  final double total;
  final double rating;
  final int numRatings;
  final int deliveryTimeMins;
  final String openingHours;
  final double? valueScore;

  const FoodOption({
    required this.categoryKey,
    required this.label,
    required this.restaurantName,
    required this.app,
    required this.location,
    required this.itemName,
    required this.category,
    required this.veg,
    required this.price,
    required this.quantity,
    required this.subtotal,
    required this.deliveryFee,
    required this.taxPercent,
    required this.tax,
    required this.discount,
    required this.total,
    required this.rating,
    required this.numRatings,
    required this.deliveryTimeMins,
    required this.openingHours,
    this.valueScore,
  });

  factory FoodOption.fromJson(
    String categoryKey,
    String label,
    Map<String, dynamic> json,
  ) {
    return FoodOption(
      categoryKey: categoryKey,
      label: label,
      restaurantName: json['restaurant_name'] as String? ?? '',
      app: json['app'] as String? ?? '',
      location: json['location'] as String? ?? '',
      itemName: json['item_name'] as String? ?? '',
      category: json['category'] as String? ?? '',
      veg: json['veg'] as bool? ?? false,
      price: (json['price'] as num? ?? 0).toDouble(),
      quantity: (json['quantity'] as num? ?? 1).toInt(),
      subtotal: (json['subtotal'] as num? ?? 0).toDouble(),
      deliveryFee: (json['delivery_fee'] as num? ?? 0).toDouble(),
      taxPercent: (json['tax_percent'] as num? ?? 0).toDouble(),
      tax: (json['tax'] as num? ?? 0).toDouble(),
      discount: (json['discount'] as num? ?? 0).toDouble(),
      total: (json['total'] as num? ?? 0).toDouble(),
      rating: (json['rating'] as num? ?? 0).toDouble(),
      numRatings: (json['num_ratings'] as num? ?? 0).toInt(),
      deliveryTimeMins: (json['delivery_time_mins'] as num? ?? 0).toInt(),
      openingHours: json['opening_hours'] as String? ?? '',
      valueScore: json['value_score'] == null
          ? null
          : (json['value_score'] as num).toDouble(),
    );
  }
}

class ComparisonResult {
  final String query;
  final int quantity;
  final double? budget;
  final bool exactMatch;
  final bool budgetMet;
  final int skippedClosed;
  final List<FoodOption> options;

  const ComparisonResult({
    required this.query,
    required this.quantity,
    required this.budget,
    required this.exactMatch,
    required this.budgetMet,
    required this.skippedClosed,
    required this.options,
  });

  factory ComparisonResult.fromJson(Map<String, dynamic> json) {
    final rawOptions = json['options'] as Map<String, dynamic>? ?? {};
    final orderedKeys = [
      ('cheapest', 'Cheapest'),
      ('best_rated', 'Best Rated'),
      ('fastest', 'Fastest'),
      ('best_value', 'Best Value'),
    ];

    final parsedOptions = <FoodOption>[];
    for (final (key, label) in orderedKeys) {
      if (rawOptions[key] is Map<String, dynamic>) {
        parsedOptions.add(
          FoodOption.fromJson(
            key,
            label,
            rawOptions[key] as Map<String, dynamic>,
          ),
        );
      }
    }

    return ComparisonResult(
      query: json['query'] as String? ?? '',
      quantity: (json['quantity'] as num? ?? 1).toInt(),
      budget: json['budget'] == null ? null : (json['budget'] as num).toDouble(),
      exactMatch: json['exact_match'] as bool? ?? true,
      budgetMet: json['budget_met'] as bool? ?? true,
      skippedClosed: (json['skipped_closed'] as num? ?? 0).toInt(),
      options: parsedOptions,
    );
  }
}

class ChatApiResponse {
  final String replyMessage;
  final ComparisonResult? comparison;

  const ChatApiResponse({
    required this.replyMessage,
    required this.comparison,
  });

  factory ChatApiResponse.fromJson(Map<String, dynamic> json) {
    final compJson = json['comparison'];
    return ChatApiResponse(
      replyMessage: json['reply_message'] as String? ?? '',
      comparison: compJson is Map<String, dynamic>
          ? ComparisonResult.fromJson(compJson)
          : null,
    );
  }
}

class DummyOrderReceipt {
  final String orderId;
  final String status;
  final String paymentStatus;
  final String placedAt;
  final String location;
  final String restaurantName;
  final String app;
  final String itemName;
  final int quantity;
  final double total;

  const DummyOrderReceipt({
    required this.orderId,
    required this.status,
    required this.paymentStatus,
    required this.placedAt,
    required this.location,
    required this.restaurantName,
    required this.app,
    required this.itemName,
    required this.quantity,
    required this.total,
  });

  factory DummyOrderReceipt.fromJson(Map<String, dynamic> json) {
    final item = json['item'] as Map<String, dynamic>? ?? {};
    return DummyOrderReceipt(
      orderId: json['order_id'] as String? ?? '',
      status: json['status'] as String? ?? '',
      paymentStatus: json['payment_status'] as String? ?? 'NO REAL PAYMENT',
      placedAt: json['placed_at'] as String? ?? '',
      location: json['location'] as String? ?? '',
      restaurantName: item['restaurant_name'] as String? ?? '',
      app: item['app'] as String? ?? '',
      itemName: item['item_name'] as String? ?? '',
      quantity: (item['quantity'] as num? ?? 1).toInt(),
      total: (item['total'] as num? ?? 0).toDouble(),
    );
  }
}
